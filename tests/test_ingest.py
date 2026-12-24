"""The hand-written partial TIFF reader must agree with a standard library."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

from sailabdesk import config, ingest


def test_partial_rain_reader_matches_rasterio(tmp_path):
    rng = np.random.default_rng(0)
    full = rng.gamma(0.4, 12, (2400, 7200)).astype("float32")
    full[rng.random(full.shape) < 0.4] = 0          # dry cells create runs
    full[:, 4900:4910] = -9999                       # nodata
    path = tmp_path / "g.tif"
    with rasterio.open(path, "w", driver="GTiff", height=2400, width=7200, count=1, dtype="float32",
                       compress="packbits", blockysize=1, transform=from_origin(-180, 60, .05, .05)) as d:
        d.write(full, 1)
    blob = path.read_bytes()

    def fake_get(url, ranges):
        ranges = [(len(blob) - b, len(blob) - 1) if a == "" else (a, b) for a, b in ranges]
        parts = [(a, blob[a:b + 1]) for a, b in ranges]
        if len(parts) == 1:
            a, c = parts[0]
            return SimpleNamespace(content=c, headers={
                "Content-Type": "image/tiff", "Content-Range": f"bytes {a}-{a+len(c)-1}/{len(blob)}"})
        body = b"".join(b"\r\n--X\r\nContent-Type: image/tiff\r\nContent-Range: bytes %d-%d/%d\r\n\r\n"
                        % (a, a + len(c) - 1, len(blob)) + c for a, c in parts)
        return SimpleNamespace(content=body, headers={"Content-Type": "multipart/byteranges; boundary=X"})

    cfg = config.load()
    # GDAL writes its directory first; move it to the end as in the real archive
    import struct
    ifd = struct.unpack("<I", blob[4:8])[0]
    if ifd < 1000:
        n = struct.unpack("<H", blob[ifd:ifd + 2])[0]
        entries = [list(struct.unpack("<HHII", blob[ifd + 2 + 12 * i: ifd + 14 + 12 * i])) for i in range(n)]
        end = len(blob)
        tables = b""
        for e in entries:
            if e[0] in (273, 279):
                w = {3: "<u2", 4: "<u4"}[e[1]]
                vals = np.frombuffer(blob, w, e[2], e[3]).astype("<u4").tobytes()
                e[1], e[3] = 4, end + 2 + 12 * n + 4 + len(tables)
                tables += vals
        blob = (blob[:4] + struct.pack("<I", end) + blob[8:] + struct.pack("<H", n)
                + b"".join(struct.pack("<HHII", *e) for e in entries) + b"\0\0\0\0" + tables)
    rows, cols, lat, lon = ingest.rain_axes(cfg)
    got = ingest.rain_grid(cfg, 5, pd.Timestamp("2024-07-01"), fake_get)
    want = full[np.ix_(rows, cols)]
    np.testing.assert_array_equal(got, np.where(want < 0, np.nan, want))
    assert abs(lat[0] - 37.175) < 1e-6 and abs(lon[0] - 60.525) < 1e-6


def test_decisions_are_monsoon_mondays():
    d = ingest.decision_dates(config.load())
    assert set(d.day_of_week) == {0} and set(d.month) == {6, 7, 8, 9}
