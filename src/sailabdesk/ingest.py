"""Download only what the study needs. Every step resumes and skips finished work."""
import hashlib
import io
import json
import re
import struct
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import zstandard
from numcodecs import Blosc, VLenUTF8

from . import http

HDX = "https://data.humdata.org/api/3/action/package_show?id="


def decision_dates(cfg):
    """Every Monday in the monsoon season of every study year."""
    out = []
    for y in cfg["years"]:
        d = pd.date_range(f"{y}-01-01", f"{y}-12-31", freq="W-MON")
        out.append(d[d.month.isin(cfg["season_months"])])
    return out[0].append(out[1:])


# ---------------------------------------------------------------- boundaries
def boundaries(cfg):
    out = cfg["data_dir"] / "raw/pak_admin_boundaries.geojson.zip"
    if not out.exists():
        src = cfg["sources"]["boundaries"]
        pkg = http.get(HDX + src["hdx_package"]).json()["result"]
        url = next(r["download_url"] for r in pkg["resources"] if r["name"] == src["resource"])
        blob = http.get(url).content
        if zipfile.ZipFile(io.BytesIO(blob)).testzip() is not None:
            raise RuntimeError("boundary archive is corrupt")
        out.write_bytes(blob)
    return out


def river_lines(cfg):
    """Natural Earth river lines, used only to draw the website map."""
    out = cfg["data_dir"] / "raw/ne_10m_rivers.geojson"
    if not out.exists():
        blob = http.get(cfg["sources"]["rivers"]).content
        if len(json.loads(blob)["features"]) < 1000:
            raise RuntimeError("river file is incomplete")
        out.write_bytes(blob)
    return out


def land(cfg):
    """Natural Earth land, used only to draw the coast on the website map."""
    out = cfg["data_dir"] / "raw/ne_10m_land.geojson"
    if not out.exists():
        blob = http.get(cfg["sources"]["land"]).content
        if not json.loads(blob)["features"]:
            raise RuntimeError("land file is incomplete")
        out.write_bytes(blob)
    return out


def river_links(cfg):
    """River stretches in the box and the stretch each one flows into (GEOGLOWS v2)."""
    out = cfg["data_dir"] / "river_links.parquet"
    if not out.exists():
        x0, y0, x1, y1 = cfg["bbox"]
        base, places = cfg["sources"]["river_links"], []
        f = pq.ParquetFile(http.RangeFile(f"{base}/package-metadata-table.parquet"))
        for i in range(f.num_row_groups):
            t = f.read_row_group(i, columns=["LINKNO", "lat", "lon"]).to_pandas()
            places.append(t[t.lon.between(x0, x1) & t.lat.between(y0, y1)])
        places = pd.concat(places).set_index("LINKNO")
        f, keep, cols = pq.ParquetFile(http.RangeFile(f"{base}/v2-model-table.parquet")), None, {}
        for c in ("LINKNO", "DSLINKNO", "USContArea"):       # one column at a time, to stay small in memory
            v = f.read(columns=[c]).column(0).to_numpy()
            keep = np.isin(v, places.index.to_numpy()) if keep is None else keep
            cols[c] = v[keep]
        t = pd.DataFrame(cols).merge(places, left_on="LINKNO", right_index=True, validate="one_to_one")
        t = t.rename(columns={"LINKNO": "link", "DSLINKNO": "down", "USContArea": "area_m2"})
        if len(t) != len(places):
            raise RuntimeError("river link tables do not match")
        t.to_parquet(out, index=False)
    return pd.read_parquet(out)


def population_grid(cfg):
    out = cfg["data_dir"] / "raw/population_2022_1km.tif"
    if not out.exists():
        blob = http.get(cfg["sources"]["population"]).content
        if blob[:2] not in (b"II", b"MM"):
            raise RuntimeError("population file is not a TIFF")
        out.write_bytes(blob)
    return out


# -------------------------------------------------------------- flood labels
def groundsource(cfg, part_mb=16):
    """Whole file in resumable parts, checked against the published MD5."""
    src = cfg["sources"]["groundsource"]
    out = cfg["data_dir"] / "raw/groundsource.parquet"
    if out.exists():
        return out
    n, step = src["bytes"], part_mb << 20
    tmp = out.with_suffix(".parts")
    tmp.mkdir(exist_ok=True)
    spans = [(a, min(a + step, n) - 1) for a in range(0, n, step)]

    def part(i):
        a, b = spans[i]
        p = tmp / f"{i:04d}"
        if not (p.exists() and p.stat().st_size == b - a + 1):
            blob = http.get(src["url"], [(a, b)]).content
            if len(blob) != b - a + 1:
                raise RuntimeError(f"short read in part {i}")
            p.write_bytes(blob)

    with ThreadPoolExecutor(http.MAX_PER_HOST) as ex:
        list(ex.map(part, range(len(spans))))
    want = next(f["checksum"] for f in http.get(src["record"]).json()["files"]
                if f["key"] == "groundsource.parquet").removeprefix("md5:")
    md5 = hashlib.md5()
    joined = out.with_suffix(".tmp")
    with joined.open("wb") as fh:
        for i in range(len(spans)):
            blob = (tmp / f"{i:04d}").read_bytes()
            md5.update(blob)
            fh.write(blob)
    if md5.hexdigest() != want:
        joined.unlink()
        raise RuntimeError("Groundsource checksum mismatch")
    joined.replace(out)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    return out


# -------------------------------------------------------------- river points
def _zarr3(url, meta, key):
    """Decode one zarr v3 chunk written as little-endian bytes + zstd."""
    blob = http.get(f"{url}/c/{key}").content
    return zstandard.ZstdDecompressor().decompressobj().decompress(blob)


def river_points(cfg):
    """Forecast points inside the box, with their row number in the forecast array."""
    out = cfg["data_dir"] / "river_points.parquet"
    if out.exists():
        return pd.read_parquet(out)
    base = cfg["sources"]["river"]
    loc = f"{base}/subhybas_outlet_locations_UNOFFICIAL.zarr"
    meta = http.get(f"{loc}/.zmetadata").json()["metadata"]

    def column(name):
        m = meta[f"{name}/.zarray"]
        k = -(-m["shape"][0] // m["chunks"][0])
        with ThreadPoolExecutor(http.MAX_PER_HOST) as ex:
            raw = list(ex.map(lambda i: Blosc().decode(http.get(f"{loc}/{name}/{i}").content), range(k)))
        if m["dtype"] == "|O":
            parts = [VLenUTF8().decode(b) for b in raw]
        else:
            parts = [np.frombuffer(b, m["dtype"]) for b in raw]
        return np.concatenate(parts)[: m["shape"][0]]

    pts = pd.DataFrame({c: column(c) for c in ("gauge_id", "latitude", "longitude")})
    x0, y0, x1, y1 = cfg["bbox"]
    pts = pts[pts.longitude.between(x0, x1) & pts.latitude.between(y0, y1)]

    flow = f"{base}/reforecast/streamflow.zarr"
    m = http.get(f"{flow}/zarr.json").json()["consolidated_metadata"]["metadata"]["gauge_id"]
    n, c = m["shape"][0], m["chunk_grid"]["configuration"]["chunk_shape"][0]
    width = m["data_type"]["configuration"]["length_bytes"] // 4
    with ThreadPoolExecutor(http.MAX_PER_HOST) as ex:
        ids = np.concatenate(list(ex.map(
            lambda i: np.frombuffer(_zarr3(f"{flow}/gauge_id", m, i), f"<U{width}"), range(-(-n // c)))))[:n]
    pts = pts.merge(pd.DataFrame({"gauge_id": ids, "row": np.arange(n)}), on="gauge_id", how="inner")
    pts = pts.sort_values("row").reset_index(drop=True)
    pts.to_parquet(out)
    return pts


class RemoteFile(io.RawIOBase):
    """Just enough of a file for pyarrow to read single columns over HTTP."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        self.size = int(http.get(url, [(0, 0)]).headers["Content-Range"].split("/")[1])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0, self.pos, self.size)[whence]
        return self.pos

    def read(self, n=-1):
        end = self.size if n < 0 else min(self.pos + n, self.size)
        if end <= self.pos:
            return b""
        blob = http.get(self.url, [(self.pos, end - 1)], timeout=300).content
        self.pos = end
        return blob


def river_thresholds(cfg, pts):
    """2-, 5- and 20-year flood flows for the kept points."""
    out = cfg["data_dir"] / "river_thresholds.parquet"
    if not out.exists():
        f = pq.ParquetFile(RemoteFile(f"{cfg['sources']['river']}/return_periods.parquet"))
        names = [f.schema.column(i).path for i in range(len(f.schema))]
        # by position: pyarrow reads the dot in "2.0" as a nested field
        cols = [names.index(c) for c in ("gauge_id", "2.0", "5.0", "20.0")]
        t = f.reader.read_all(column_indices=cols).to_pandas(ignore_metadata=True)
        t[t.gauge_id.isin(set(pts.gauge_id))].reset_index(drop=True).to_parquet(out)
    return pd.read_parquet(out)


def river_forecasts(cfg, pts, log=print):
    """Keep Monday issue dates only; the 20 MB global chunks are decoded and dropped."""
    outdir = cfg["data_dir"] / "river"
    outdir.mkdir(exist_ok=True)
    flow = f"{cfg['sources']['river']}/reforecast/streamflow.zarr"
    meta = http.get(f"{flow}/zarr.json").json()["consolidated_metadata"]["metadata"]
    days = np.frombuffer(_zarr3(f"{flow}/issue_time", meta["issue_time"], 0), "<i8")
    leads = np.frombuffer(_zarr3(f"{flow}/lead_time", meta["lead_time"], 0), "<i8")
    issue = pd.Timestamp("2016-01-01") + pd.to_timedelta(days, "D")
    want = np.flatnonzero(issue.isin(decision_dates(cfg)))
    size, n_issue, n_lead = meta["streamflow"]["chunk_grid"]["configuration"]["chunk_shape"]
    np.savez(outdir / "axes.npz", issue=issue[want].values.astype("datetime64[D]"), lead=leads)
    groups = list(pts.groupby(pts.row // size))
    done, lock = [0], threading.Lock()

    def chunk(item):
        k, g = item
        p = outdir / f"{k}.npy"
        if not p.exists():
            raw = _zarr3(f"{flow}/streamflow", None, f"{k}/0/0")
            a = np.frombuffer(raw, "<f4").reshape(size, n_issue, n_lead)
            tmp = p.with_suffix(".tmp")
            with tmp.open("wb") as fh:
                np.save(fh, a[(g.row % size).to_numpy()][:, want, :])
            tmp.replace(p)
        with lock:
            done[0] += 1
            if done[0] % 10 == 0 or done[0] == len(groups):
                log(f"river chunks {done[0]}/{len(groups)}", flush=True)

    with ThreadPoolExecutor(http.MAX_PER_HOST) as ex:
        list(ex.map(chunk, groups))
    return outdir


# ------------------------------------------------------------ rain forecasts
# The archive holds 60 MB global grids, one PackBits-compressed strip per row.
# We read every 4th row (0.2 deg; the forecast itself is about 0.25 deg) and only the
# part of each row up to the study box: about 1.4 MB per file.
RAIN_NX, RAIN_NY, RAIN_STEP, RAIN_STRIDE = 7200, 2400, 0.05, 4


def rain_axes(cfg):
    """Row and column numbers read from the global grid, with cell-centre coordinates."""
    x0, y0, x1, y1 = cfg["bbox"]
    rows = np.arange(round((60 - y1) / RAIN_STEP), round((60 - y0) / RAIN_STEP), RAIN_STRIDE)
    cols = np.arange(round((x0 + 180) / RAIN_STEP), round((x1 + 180) / RAIN_STEP))
    return rows, cols, 60 - (rows + 0.5) * RAIN_STEP, -180 + (cols + 0.5) * RAIN_STEP


def unpackbits(blob, need):
    """Decode PackBits until `need` bytes are available."""
    out, i = bytearray(), 0
    while len(out) < need:
        n = blob[i]
        if n < 128:
            out += blob[i + 1: i + n + 2]
            i += n + 2
        elif n > 128:
            out += blob[i + 1: i + 2] * (257 - n)
            i += 2
        else:
            i += 1
    return bytes(out[:need])


def tiff_strips(tail, tail_start, ifd):
    """Strip offsets and sizes from the directory at the end of the file."""
    b = tail[ifd - tail_start:]
    tags = {}
    for i in range(struct.unpack("<H", b[:2])[0]):
        t, _, count, value = struct.unpack("<HHII", b[2 + 12 * i: 14 + 12 * i])
        tags[t] = (count, value)
    layout = [tags[k][1] for k in (256, 257, 258, 259, 278)]
    if layout != [RAIN_NX, RAIN_NY, 32, 32773, 1]:
        raise RuntimeError(f"unexpected rain file layout {layout}")

    def table(tag):
        n, at = tags[tag]
        return np.frombuffer(tail[at - tail_start: at - tail_start + 4 * n], "<u4").astype("int64")

    return table(273), table(279)


def byte_ranges(r):
    """Map start byte -> content for a single or multipart 206 response."""
    if "multipart" not in r.headers["Content-Type"]:
        return {int(re.match(r"bytes (\d+)", r.headers["Content-Range"])[1]): r.content}
    out = {}
    for m in re.finditer(rb"Content-Range: bytes (\d+)-(\d+)/\d+\r\n(?:[^\r\n]+\r\n)*\r\n", r.content, re.I):
        a, b = int(m[1]), int(m[2])
        out[a] = r.content[m.end(): m.end() + b - a + 1]
    return out


def rain_grid(cfg, days, date, get=http.get):
    """Forecast rain total (mm) for the `days` days starting on the issue date."""
    rows, cols, _, _ = rain_axes(cfg)
    url = f"{cfg['sources']['rain']}/{days:02d}_day/global/data/{date:%Y}/c3g_{date:%Y.%m.%d}.tif"
    r = get(url, [(0, 7), ("", 20000)])      # header, plus the directory in the last 20 KB
    parts = byte_ranges(r)
    start = max(parts)
    magic, ifd = struct.unpack("<4sI", parts[0])
    if magic != b"II*\0" or ifd < start:
        raise RuntimeError(f"unexpected TIFF structure: {url}")
    offsets, sizes = tiff_strips(parts[start], start, ifd)
    need = int(cols[-1] + 1) * 4
    cap = need + need // 128 + 2            # worst-case PackBits expansion
    spans = [(int(offsets[r]), int(offsets[r] + min(sizes[r], cap)) - 1) for r in rows]
    got = byte_ranges(get(url, spans))
    grid = np.stack([np.frombuffer(unpackbits(got[a], need), "<f4")[cols[0]:] for a, _ in spans])
    return np.where(grid < 0, np.nan, grid).astype("float32")


def rain_forecasts(cfg, log=print):
    outdir = cfg["data_dir"] / "rain"
    outdir.mkdir(exist_ok=True)
    jobs = [(n, d) for d in decision_dates(cfg) for n in (5, 10) if d.year != 2020]
    done, missing, lock = [0], [], threading.Lock()

    def one(job):
        n, d = job
        p = outdir / f"{n:02d}_{d:%Y%m%d}.npy"
        if not p.exists():
            try:
                tmp = p.with_suffix(".tmp")
                with tmp.open("wb") as fh:
                    np.save(fh, rain_grid(cfg, n, d))
                tmp.replace(p)
            except FileNotFoundError:
                with lock:
                    missing.append(p.stem)
        with lock:
            done[0] += 1
            if done[0] % 50 == 0 or done[0] == len(jobs):
                log(f"rain files {done[0]}/{len(jobs)}", flush=True)

    with ThreadPoolExecutor(http.MAX_PER_HOST) as ex:
        list(ex.map(one, jobs))
    (outdir / "missing.json").write_text(json.dumps(sorted(missing)))
    return outdir
