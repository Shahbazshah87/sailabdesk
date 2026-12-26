"""Put the numbers into the README straight from the result file."""
import json
import re

from .config import ROOT
from .figures import answers, draw, later_studies, site_results
from .publish import add_new_model, basemap, officer_page


def _table(t):
    rows = [t["head"], ["---"] * len(t["head"]), *t["rows"]]
    return "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows)


def update_readme(r, stage, path=ROOT / "README.md"):
    s = site_results(r, stage)
    parts = [f"## {s['title']}", *s["intro"], f"![Share of flooded district-weeks covered by each method](figures/{stage}_coverage.png)"]
    for t in s["tables"]:
        parts += [f"### {t['title']}", _table(t)] + ([t["note"]] if t.get("note") else [])
    parts += [f"![Coverage by number of slots](figures/{stage}_slots.png)",
              f"![Slots used and floods reported, week by week](figures/{stage}_timing.png)"]
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(r"(<!-- results:start -->\n).*?(\n<!-- results:end -->)",
                     lambda m: m[1] + "\n\n".join(parts) + m[2], text, flags=re.S)
    if n != 1:
        raise RuntimeError("README result markers are missing")
    path.write_text(new, encoding="utf-8")


def website_results(r, stage):
    """The results page: the main study, then the later ones where their result files exist."""
    read = lambda name: json.loads(f.read_text(encoding="utf-8")) if (f := ROOT / f"results/{name}.json").exists() else None
    s = site_results(r, stage)
    s["tables"] += later_studies(read("second_study"), read("officer_study"), read("officer_reasons"), read("people_study"))
    s["answers"] = answers(r, read("second_study"), read("officer_study"), read("people_study"))
    data = s["sections"][-1]["items"]
    data[1:1] = ["Which river flows where: GEOGLOWS v2, CC BY 4.0."]
    if (ROOT / "results/officer_study.json").exists():
        data.append("Duty officer: Qwen3.5 2B by Alibaba Cloud, Apache 2.0, run with llama.cpp, MIT.")
    return s


def rewrite(cfg, stage):
    """Redraw figures, map and text from the saved results. No model runs again."""
    r = json.loads((ROOT / f"results/{stage}.json").read_text(encoding="utf-8"))
    draw(r, stage)
    update_readme(r, stage)
    f = cfg["data_dir"] / "site/site.json"
    site = json.loads(f.read_text(encoding="utf-8"))
    if site["stage"] != stage:
        raise RuntimeError(f"the website holds {site['stage']} data, not {stage}")
    f.write_text(json.dumps(site | basemap(cfg) | officer_page(cfg) | {"results": website_results(r, stage)}, ensure_ascii=False), encoding="utf-8")
    add_new_model(cfg)
