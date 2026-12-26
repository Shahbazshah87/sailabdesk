"""Fourth study (docs/people_study.md): a list that reaches more people. Uses saved scores; fits nothing.

  uv run python scripts/people_study.py
"""
import json

import pandas as pd

from sailabdesk import config, people, rolling
from sailabdesk.config import ROOT

if __name__ == "__main__":
    cfg = config.load()
    out = cfg["data_dir"] / "second"
    p = pd.read_parquet(out / "panel.parquet")
    p = p[p.week.dt.year.isin(rolling.YEARS)]
    s = pd.concat(pd.read_parquet(out / f"lightgbm_upstream_{y}.parquet") for y in rolling.YEARS)
    p = p.merge(s, on=["week", "district"], validate="one_to_one")
    r = people.compare(p, p.score, cfg, rolling.YEARS)
    (ROOT / "results/people_study.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r, indent=1, ensure_ascii=False))
