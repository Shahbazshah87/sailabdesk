"""Which districts send water to which, and which ones touch."""
import numpy as np
import pandas as pd
import shapely

from . import ingest, labels

MIN_AREA = 200e6        # m2; smaller streams wander across borders and say little about floods
DECAY, STEPS = 0.7, 6


def crossings(links, district_of):
    """Drained area (m2) carried from one district into the next, by following each stretch downstream.

    `links` has link, down and area_m2; `district_of` maps a stretch to its district. Water that
    leaves the districts and comes back later (through another country) still counts.
    """
    down, area = links.set_index("link").down.to_dict(), links.set_index("link").area_m2.to_dict()
    out = {}
    for link, a in district_of.items():
        if area[link] < MIN_AREA:
            continue
        nxt = down.get(link)
        if nxt in district_of and district_of[nxt] == a:
            continue
        seen = 0
        while nxt in down and nxt not in district_of and seen < 500:
            nxt, seen = down[nxt], seen + 1
        b = district_of.get(nxt)
        if b is not None and b != a:
            out[a, b] = out.get((a, b), 0) + area[link]
    return out


def upstream_weights(cross, ids):
    """Row = receiving district, column = sending district. Nearby senders count more."""
    n, at = len(ids), {d: i for i, d in enumerate(ids)}
    m = np.zeros((n, n))
    for (a, b), v in cross.items():
        m[at[b], at[a]] += v
    m = np.clip(m - m.T, 0, None)                     # a river along a border crosses it both ways; keep the net flow
    share = m / np.maximum(m.sum(1, keepdims=True), 1)
    reach, step = share.copy(), share.copy()
    for _ in range(STEPS - 1):
        step = DECAY * step @ share
        reach += step
    np.fill_diagonal(reach, 0)
    return reach


def touching(d):
    """1 where two districts share a border (within about 1 km)."""
    g = d.geometry.to_numpy()
    a, b = shapely.STRtree(g).query(g, predicate="dwithin", distance=0.01)
    m = np.zeros((len(d), len(d)))
    m[a, b] = 1
    np.fill_diagonal(m, 0)
    return m


def graph(cfg):
    """District ids, upstream weights and border links, in one fixed order."""
    out = cfg["data_dir"] / "district_graph.npz"
    if not out.exists():
        d = labels.districts(cfg)
        links = ingest.river_links(cfg)
        rec, dis = shapely.STRtree(d.geometry.to_numpy()).query(shapely.points(links.lon, links.lat), predicate="within")
        where = pd.Series(d.district.to_numpy()[dis], index=links.link.to_numpy()[rec])
        where = where[~where.index.duplicated()].to_dict()
        np.savez(out, ids=d.district.to_numpy().astype(str), up=upstream_weights(crossings(links, where), d.district.tolist()), near=touching(d))
    return dict(np.load(out))
