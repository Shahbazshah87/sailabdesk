"""Local website: replays past weeks, records human decisions, answers what-if questions."""
import csv
import datetime
import io
import json
import pickle
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from ..config import load

STATIC = Path(__file__).parent / "static"
FIELDS = ["id", "time", "week", "slots", "district", "district_name", "action", "replacement", "replacement_name", "reason"]


class Decision(BaseModel):
    week: datetime.date
    slots: int = Field(ge=1, le=30)
    district: str = Field(max_length=40)
    action: Literal["accept", "override"]
    replacement: str | None = Field(None, max_length=40)
    reason: str = Field("", max_length=500)

    @model_validator(mode="after")
    def _override_needs_a_reason(self):
        if self.action == "override" and (not self.replacement or not self.reason.strip()):
            raise ValueError("an override needs a replacement district and a reason")
        if self.action == "accept":
            self.replacement = None
        return self


class WhatIf(BaseModel):
    week: datetime.date
    district: str = Field(max_length=40)
    rain: float = Field(1, ge=0, le=5)
    river: float = Field(1, ge=0, le=5)
    model: Literal["old", "new"] = "old"
    people: float = Field(0, ge=0, le=1)          # how much the number of people counts in the rank


def csv_safe(v):
    """Stop spreadsheet programs from running typed text as a formula."""
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in "=+-@\t\r" else v


def create_app(site=None, database=None):
    root = load()["data_dir"]
    site, database = Path(site or root / "site"), Path(database or root / "decisions.sqlite")
    if not (site / "site.json").exists():
        raise SystemExit("No website data yet. Run: uv run python scripts/run_all.py")
    info = json.loads((site / "site.json").read_text(encoding="utf-8"))
    weeks, known = {w["week"] for w in info["weeks"]}, {d["id"]: d["name"] for d in info["districts"]}
    if (site / "officer.json").exists():
        weeks |= {w["week"] for w in json.loads((site / "officer.json").read_text(encoding="utf-8"))["weeks"]}
    bundles = {}
    for name, f in (("old", site / "whatif.pkl"), ("new", site / "whatif_new.pkl")):
        if f.exists():
            with f.open("rb") as fh:                   # written by our own pipeline
                bundles[name] = pickle.load(fh)
    app = FastAPI(title="SailabDesk")

    def db():
        c = sqlite3.connect(database)
        c.execute("create table if not exists decisions (id integer primary key, time text, week text, "
                  "slots integer, district text, action text, replacement text, reason text)")
        c.row_factory = sqlite3.Row
        return c

    def rows():
        with closing(db()) as c:
            return [dict(r) | {"district_name": known.get(r["district"]), "replacement_name": known.get(r["replacement"])}
                    for r in c.execute("select * from decisions order by id desc")]

    def check(week, *districts):
        if str(week) not in weeks:
            raise HTTPException(404, "unknown week")
        if any(d not in known for d in districts):
            raise HTTPException(404, "unknown district")

    @app.get("/")
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/data/{name}")
    def data(name: str):
        if not re.fullmatch(r"(site|officer|week-\d{4}-\d\d-\d\d)\.json", name) or not (site / name).exists():
            raise HTTPException(404)
        return FileResponse(site / name, media_type="application/json")

    @app.get("/api/decisions")
    def decisions():
        return rows()

    @app.post("/api/decisions", status_code=201)
    def decide(d: Decision):
        check(d.week, d.district, *([d.replacement] if d.replacement else []))
        with closing(db()) as c, c:
            cur = c.execute("insert into decisions (time, week, slots, district, action, replacement, reason) "
                            "values (?,?,?,?,?,?,?)",
                            (datetime.datetime.now().isoformat(timespec="seconds"), str(d.week), d.slots,
                             d.district, d.action, d.replacement, d.reason.strip()))
            return {"id": cur.lastrowid}

    @app.get("/api/decisions.csv")
    def export():
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(FIELDS)
        w.writerows([[csv_safe(r[f]) for f in FIELDS] for r in rows()])
        return Response("\ufeff" + out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=decisions.csv"})

    @app.post("/api/whatif")
    def whatif(q: WhatIf):
        check(q.week, q.district)
        if q.model not in bundles:
            raise HTTPException(404, "this model is not on this website")
        bundle = bundles[q.model]
        p = bundle["panel"]
        p = p[p.week == pd.Timestamp(q.week)].copy()
        if p.empty:
            raise HTTPException(404, "this model does not cover that week")
        order = lambda chance: bundle["predict"].raw(p, q.week.year) * p.population.to_numpy() ** q.people if q.people else chance
        before = bundle["predict"](p, q.week.year)
        first = order(before)
        i = (p.district == q.district).to_numpy()
        for prefix, factor in (("rain", q.rain), ("river", q.river)):
            for c in [c for c in p.columns if c.startswith(prefix)]:
                if c == "river_rise":
                    continue
                if c == "river_log_flow":
                    p.loc[i, c] = np.log1p(np.expm1(p.loc[i, c]) * factor)
                else:
                    p.loc[i, c] = p.loc[i, c] * factor
        after = bundle["predict"](p, q.week.year)
        rank = lambda s: int((s > s[i][0]).sum() + 1)
        return {"before": {"p": float(before[i][0]), "rank": rank(first)},
                "after": {"p": float(after[i][0]), "rank": rank(order(after))}}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
