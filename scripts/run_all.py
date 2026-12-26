"""One command for the whole project.

  uv run python scripts/run_all.py            download, check on 2024, build the website data
  uv run python scripts/run_all.py --test     open the test years (once, after pre-registration)
  uv run python scripts/run_all.py --report   redraw the final figures and text from saved results
  uv run python scripts/run_all.py --smoke    quick check on made-up data, no download
  uv run python scripts/run_all.py --serve    start the website at http://127.0.0.1:8000
  uv run python scripts/run_all.py --export   write a read-only copy of the website to dist/
"""
import argparse
import json
import shutil
import subprocess
import sys

from sailabdesk import config, features, ingest, labels


def download(cfg):
    ingest.boundaries(cfg)
    ingest.groundsource(cfg)
    ingest.population_grid(cfg)
    d = labels.districts(cfg)
    labels.flood_records(cfg)
    pts = ingest.river_points(cfg)
    levels = ingest.river_thresholds(cfg, pts)
    ingest.river_forecasts(cfg, features.select_points(cfg, d, pts, levels))
    ingest.rain_forecasts(cfg)


def quality(cfg, panel):
    """What is missing, by year, before anyone trusts a number."""
    cols = ["rain5_mean", "river_peak_ratio2"]
    t = panel.assign(year=panel.week.dt.year).groupby("year").agg(
        weeks=("week", "nunique"), flooded=("flooded", "sum"), **{f"missing_{c}": (c, lambda s: s.isna().mean()) for c in cols})
    out = {"by_year": json.loads(t.round(3).to_json(orient="index")),
           "labels": json.loads((cfg["data_dir"] / "label_audit.json").read_text(encoding="utf-8"))}
    from sailabdesk.study import _save
    _save("data_quality.json", out)
    print(t.round(3).to_string())


def export(cfg):
    """Static copy for a plain web host. Decisions then stay in the visitor's own browser."""
    from sailabdesk.web.app import STATIC
    out = config.ROOT / "dist"
    (out / "static").mkdir(parents=True, exist_ok=True)
    (out / "data").mkdir(exist_ok=True)
    for old in (out / "data").glob("*.json"):
        old.unlink()
    shutil.copy(STATIC / "index.html", out / "index.html")
    for f in ("app.js", "ur.js", "style.css"):
        shutil.copy(STATIC / f, out / "static" / f)
    shutil.rmtree(out / "static/fonts", ignore_errors=True)
    shutil.copytree(STATIC / "fonts", out / "static/fonts")
    for f in (cfg["data_dir"] / "site").glob("*.json"):
        shutil.copy(f, out / "data" / f.name)
    site = json.loads((out / "data/site.json").read_text(encoding="utf-8"))
    (out / "data/site.json").write_text(json.dumps(site | {"static": True}, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}")


def main():
    a = argparse.ArgumentParser()
    for f in ("test", "report", "smoke", "serve", "export"):
        a.add_argument(f"--{f}", action="store_true")
    a = a.parse_args()
    if a.smoke:
        sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q"], cwd=config.ROOT))
    if a.serve:
        import uvicorn
        from sailabdesk.web.app import create_app
        uvicorn.run(create_app(), host="127.0.0.1", port=8000)
        return
    if a.report:
        from sailabdesk import report
        report.rewrite(config.load(), "test")
        return
    if a.export:
        export(config.load())
        return
    from sailabdesk import figures, report, study
    cfg = config.load()
    download(cfg)
    if a.test:
        panel, settings, fitted, r = study.test(cfg)
        stage = "test"
    else:
        panel, settings, fitted, r = study.validate(cfg)
        stage = "validation"
        quality(cfg, panel)
    figures.draw(r, stage)
    report.update_readme(r, stage)
    study.make_site(cfg, panel, settings, fitted, report.website_results(r, stage), stage)
    print(json.dumps({k: r[k] for k in ("H1", "H2", "H3")}, indent=1))


if __name__ == "__main__":
    main()
