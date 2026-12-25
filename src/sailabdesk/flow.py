"""Which districts send water to which, and which ones touch."""
import numpy as np
import pandas as pd
import shapely

from . import ingest, labels

MIN_AREA = 200e6        # m2; smaller streams wander across borders and say little about floods
DECAY, REACH = 0.7, 6


def upstream_weights(links, district_of, ids):
    """Row = receiving district, column = sending district.

    Follows every river downstream from the point where it leaves a district for good, so a river
    that wanders along a border is not counted as flowing back. The weight is the drained area at
    that point over the largest drained area in the receiving district, times DECAY for each
    district in between. Water may pass through another country on the way.
    """
    down, area = dict(zip(links.link, links.down)), dict(zip(links.link, links.area_m2))
    at, w, largest = {d: i for i, d in enumerate(ids)}, np.zeros((len(ids), len(ids))), np.zeros(len(ids))
    for link, a in district_of.items():
        largest[at[a]] = max(largest[at[a]], area[link])
    for link, a in district_of.items():
        if area[link] < MIN_AREA or district_of.get(down[link]) == a:
            continue
        met, nxt = [], down[link]
        while nxt in down and len(met) <= REACH:
            b = district_of.get(nxt)
            if b == a:
                met = []                                  # it comes back: a later exit speaks for this river
                break
            if b is not None and b not in met:
                met.append(b)
            nxt = down[nxt]
        for hops, b in enumerate(met[:REACH]):
            w[at[b], at[a]] += DECAY ** hops * area[link]
    return np.minimum(w / np.maximum(largest, 1)[:, None], 1)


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
        np.savez(out, ids=d.district.to_numpy().astype(str), up=upstream_weights(links, where, d.district.tolist()), near=touching(d))
    return dict(np.load(out))
