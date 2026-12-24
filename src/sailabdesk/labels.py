"""Turn news-derived flood records into district-week labels.

A record belongs to the one district holding most of its area, and only if that is at
least half of it. Province-sized or border-straddling records therefore drop out.
"""
import json
import zipfile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import shapely

from . import ingest


# News says "Karachi", so its city districts are one unit. The two excluded polygons are
# areas where Pakistan's disaster agencies do not operate; no position on status is implied.
MERGE = {"Karachi": ["Central Karachi", "East Karachi", "Korangi Karachi", "Malir Karachi",
                     "South Karachi", "West Karachi"]}
EXCLUDE = ["Jammu and Kashmir", "Siachen Glacier"]


def districts(cfg):
    """One row per district: id, name, province, area and simplified geometry."""
    out = cfg["data_dir"] / "districts.parquet"
    if not out.exists():
        with zipfile.ZipFile(ingest.boundaries(cfg)) as z:
            feats = json.load(z.open("pak_admin3.geojson"))["features"]
        d = pd.DataFrame([{"district": f["properties"]["adm3_pcode"], "name": f["properties"]["adm3_name"],
                           "province": f["properties"]["adm1_name"],
                           "geometry": shapely.make_valid(shapely.geometry.shape(f["geometry"]))} for f in feats])
        d = d[~d.name.isin(EXCLUDE)]
        for name, parts in MERGE.items():
            m = d[d.name.isin(parts)]
            if len(m) != len(parts):
                raise RuntimeError(f"expected {parts}, found {m.name.tolist()}")
            one = m.iloc[[0]].assign(name=name)
            one["geometry"] = [shapely.union_all(m.geometry.to_numpy())]
            d = pd.concat([d.drop(m.index), one])
        if d.district.duplicated().any() or d.name.duplicated().any():
            raise RuntimeError("duplicate districts")
        geo = shapely.make_valid(shapely.simplify(d.geometry.to_numpy(), 0.002))
        d = d.assign(area_km2=_km2(geo), wkb=shapely.to_wkb(geo)).drop(columns="geometry")
        d.sort_values("district").reset_index(drop=True).to_parquet(out)
    d = pd.read_parquet(out)
    d["geometry"] = shapely.from_wkb(d.wkb.to_numpy())
    return d.drop(columns="wkb")


def population(cfg, d):
    """People per district in 2022 (WorldPop 1 km). Used for scoring only, never as a model input."""
    import rasterio
    from rasterio.features import rasterize
    with rasterio.open(ingest.population_grid(cfg)) as src:
        people = src.read(1, masked=True).filled(0).clip(min=0)
        owner = rasterize([(g, i + 1) for i, g in enumerate(d.geometry)], out_shape=src.shape, transform=src.transform, dtype="int32")
    total = np.bincount(owner.ravel(), weights=people.ravel().astype(float), minlength=len(d) + 1)[1:]
    return pd.Series(total, index=d.district.to_numpy(), name="population")


def _km2(geo):
    """Area with a cosine correction; accurate to about 1% at these sizes."""
    lat = shapely.get_y(shapely.centroid(geo))
    return shapely.area(geo) * 111.32 * 110.95 * np.cos(np.radians(lat))


def assign(geo, d):
    """Index of the district containing at least half of each geometry, else -1."""
    tree = shapely.STRtree(d.geometry.to_numpy())
    rec, dis = tree.query(geo, predicate="intersects")
    inter = shapely.area(shapely.intersection(geo[rec], d.geometry.to_numpy()[dis]))
    whole = shapely.area(geo[rec])
    share = np.divide(inter, whole, out=np.ones_like(inter), where=whole > 0)
    t = pd.DataFrame({"rec": rec, "dis": dis, "share": share}).sort_values(["rec", "share", "dis"])
    t = t.groupby("rec").last()
    t = t[t.share >= 0.5]
    out = np.full(len(geo), -1)
    out[t.index.to_numpy()] = t.dis.to_numpy()
    return out


def flood_records(cfg):
    """Flood records assigned to Pakistani districts."""
    out = cfg["data_dir"] / "flood_records.parquet"
    if out.exists():
        return pd.read_parquet(out)
    d = districts(cfg)
    x0, y0, x1, y1 = shapely.total_bounds(d.geometry.to_numpy())
    country = shapely.union_all(d.geometry.to_numpy())
    shapely.prepare(country)
    keep, dropped, touched = [], [], 0
    cols = ["uuid", "flood_start_date", "flood_end_date", "earliest_publish_date",
            "english_location_name", "location_type", "area_km2", "geometry"]
    for batch in pq.ParquetFile(ingest.groundsource(cfg)).iter_batches(20000, columns=cols):
        geo = shapely.from_wkb(batch.column("geometry").to_numpy(zero_copy_only=False))
        b = shapely.bounds(geo)
        near = (b[:, 0] <= x1) & (b[:, 2] >= x0) & (b[:, 1] <= y1) & (b[:, 3] >= y0)
        if not near.any():
            continue
        geo = shapely.make_valid(geo[near])
        t = batch.drop_columns(["geometry"]).filter(near).to_pandas()
        idx = assign(geo, d)
        inside = shapely.intersects(geo, country)
        touched += int(inside.sum())
        dropped.append(t[inside & (idx < 0)])
        t = t[idx >= 0].assign(district=d.district.to_numpy()[idx[idx >= 0]])
        keep.append(t)
    r = pd.concat(keep, ignore_index=True)
    for c, new in (("flood_start_date", "start"), ("flood_end_date", "end"),
                   ("earliest_publish_date", "published")):
        r[new] = pd.to_datetime(r.pop(c)).dt.normalize()
    r = r.sort_values(["start", "uuid"]).reset_index(drop=True)
    r.attrs = {}
    r.to_parquet(out)
    (cfg["data_dir"] / "label_audit.json").write_text(json.dumps(
        {
        "records_touching_pakistan": touched, "records_assigned_to_a_district": len(r),
        "most_common_dropped": pd.concat(dropped).english_location_name.value_counts().head(25).to_dict()},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def weekly_labels(records, district_ids, dates, horizon):
    """Count records starting in (Monday, Monday + horizon] for each district and week."""
    index = pd.MultiIndex.from_product([dates, district_ids], names=["week", "district"])
    dates = pd.DatetimeIndex(dates).sort_values()
    # the decision day itself is excluded: that flood may already be known
    pos = dates.searchsorted(records.start) - 1
    ok = (pos >= 0) & ((records.start - dates[np.maximum(pos, 0)]).dt.days.between(1, horizon)).to_numpy()
    n = (records[ok].assign(week=dates[pos[ok]]).groupby(["week", "district"]).size()
         .reindex(index, fill_value=0))
    return n.rename("records").reset_index()
