"""The flood network: reads daily river forecasts, shares them along the river map, remembers four weeks.

Needs PyTorch (`uv sync --group deep`). The website does not import this file.
"""
import numpy as np
import torch
from sklearn.metrics import average_precision_score
from torch import nn
from torch.nn import functional as F

SETTINGS = [dict(hidden=h, dropout=d, decay=w) for h in (16, 32) for d, w in ((0.1, 1e-3), (0.4, 3e-2))]
EPOCHS, PATIENCE, BATCH, RATE, RANK_WEIGHT = 60, 12, 8, 3e-3, 0.1


class MapLayer(nn.Module):
    """Each district listens to the districts upstream of it and to those it touches."""

    def __init__(self, h, dropout):
        super().__init__()
        self.own, self.up, self.near = nn.Linear(h, h), nn.Linear(h, h, bias=False), nn.Linear(h, h, bias=False)
        self.gate, self.norm, self.drop = nn.Linear(3 * h, 2), nn.LayerNorm(h), nn.Dropout(dropout)

    def forward(self, x, up, near):
        a, b = up @ self.up(x), near @ self.near(x)
        g = torch.sigmoid(self.gate(torch.cat([x, a, b], -1)))
        return self.norm(x + self.drop(F.gelu(self.own(x) + g[..., :1] * a + g[..., 1:] * b)))


class FloodNet(nn.Module):
    def __init__(self, n_flat, hidden, dropout, base_rate):
        super().__init__()
        h = hidden
        self.days = nn.Sequential(nn.Conv1d(2, h, 3, padding=1), nn.GELU(), nn.Conv1d(h, h, 3, padding=1), nn.GELU())
        self.look = nn.Linear(h, 1)
        self.flat = nn.Sequential(nn.Linear(n_flat + 1, h), nn.GELU(), nn.Dropout(dropout))
        self.mix = nn.Sequential(nn.Linear(2 * h, h), nn.GELU())
        self.layers = nn.ModuleList(MapLayer(h, dropout) for _ in range(2))
        self.time = nn.GRU(h, h, batch_first=True)
        self.out = nn.Linear(h, 1)
        nn.init.constant_(self.out.bias, float(np.log(base_rate / (1 - base_rate))))

    def forward(self, flat, river, has, size, up, near, back):
        """flat [W,N,F+1], river [W,N,P,L], has [N,P] (point exists), size [N,P]; `back` [B,T] says which
        of the W weeks each answer looks back on. Returns logits [B,N]."""
        W, N, P, L = river.shape
        x = torch.stack([river, size[None, :, :, None].expand(W, N, P, L)], 3).reshape(-1, 2, L)
        x = self.days(x).amax(-1).reshape(W, N, P, -1)
        w = self.look(x).squeeze(-1).masked_fill(~has, -1e4)
        x = (torch.softmax(w, -1) * has).unsqueeze(-1).mul(x).sum(2)        # no point: all zeros
        x = self.mix(torch.cat([x, self.flat(flat)], -1))
        for layer in self.layers:
            x = layer(x, up, near)
        B, T = back.shape
        x = self.time(x[back].transpose(1, 2).reshape(B * N, T, -1))[0][:, -1]
        return self.out(x).reshape(B, N)


class Data:
    """Weeks in order, districts in graph order. `fit` marks the weeks used for scaling, unless `scale` is given."""

    def __init__(self, weeks, flat, river, size, y, up, near, fit, lags=4, scale=None):
        t = lambda a: torch.as_tensor(np.asarray(a), dtype=torch.float32)
        mean, sd = self.scale = scale or (np.nanmean(flat[fit], (0, 1)), np.nanstd(flat[fit], (0, 1)) + 1e-6)
        z = np.clip(np.nan_to_num((flat - mean) / sd), -6, 6)
        here = np.ones(z.shape[:2] + (1,))
        pad = lambda a: np.concatenate([np.zeros((1, *a.shape[1:])), a])       # row 0 = "no such week"
        self.flat, self.river = t(pad(np.concatenate([z, here], -1))), t(pad(np.nan_to_num(river)))
        self.has, self.size = torch.as_tensor(np.isfinite(size)), t(np.nan_to_num(size))
        self.y, self.up, self.near = t(y), t(up), t(near / np.maximum(near.sum(1, keepdims=True), 1))
        self.weeks, at = weeks, {w: i + 1 for i, w in enumerate(weeks)}
        self.back = np.array([[at.get(w - np.timedelta64(7 * k, "D"), 0) for k in range(lags - 1, -1, -1)] for w in weeks])

    def run(self, net, rows, use_map):
        weeks, where = np.unique(self.back[rows], return_inverse=True)        # read every week once
        z = 1.0 if use_map else 0.0
        return net(self.flat[weeks], self.river[weeks], self.has, self.size, z * self.up, z * self.near,
                   torch.as_tensor(where.reshape(len(rows), -1)))


def loss_of(logit, y):
    """Is each district right, and are the flooded ones ranked first within the week?"""
    some = y.sum(1) > 0
    rank = -(F.log_softmax(logit[some], 1) * y[some]).sum(1) / y[some].sum(1)
    return F.binary_cross_entropy_with_logits(logit, y) + RANK_WEIGHT * (rank.mean() if some.any() else 0.0)


def batches(rows, rng):
    """Runs of neighbouring weeks, cut at a new place each pass, in random order."""
    cuts = np.arange(int(rng.integers(1, BATCH + 1)), len(rows), BATCH)
    parts = [b for b in np.split(np.sort(rows), cuts) if len(b)]
    return [parts[i] for i in rng.permutation(len(parts))]


def predict(net, data, rows, use_map):
    net.eval()
    with torch.no_grad():
        return np.concatenate([data.run(net, r, use_map).numpy() for r in np.array_split(rows, max(1, len(rows) // 16))])


def best_pass(trail):
    """(score, pass) with the best average over three neighbouring passes, so one lucky pass cannot decide."""
    if len(trail) < 3:
        return -1.0, 0
    mean = np.convolve(trail, np.ones(3) / 3, "valid")
    return float(mean.max()), int(mean.argmax()) + 2


def train(data, rows, settings, seed, use_map, epochs=EPOCHS, check=None):
    """Fit on `rows` and return the network. With `check` rows, return instead the number of passes
    that gave the best average precision on them, and that value."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = FloodNet(data.flat.shape[-1] - 1, settings["hidden"], settings["dropout"], float(data.y[rows].mean()))
    opt = torch.optim.AdamW(net.parameters(), lr=RATE, weight_decay=settings["decay"])
    trail = []
    for e in range(1, epochs + 1):
        net.train()
        for r in batches(rows, rng):
            opt.zero_grad()
            loss = loss_of(data.run(net, r, use_map), data.y[r])
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        if check is not None:
            trail.append(average_precision_score(data.y[check].numpy().ravel(), predict(net, data, check, use_map).ravel()))
            if len(trail) - best_pass(trail)[1] >= PATIENCE:
                break
    return net if check is None else best_pass(trail)[::-1]
