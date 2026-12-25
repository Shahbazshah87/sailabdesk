"""Put the numbers into the README straight from the result file."""
import re

from .config import ROOT
from .figures import site_results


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
