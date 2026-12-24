"""The test years can be opened once, and only after pre-registration is committed."""
import datetime
import hashlib
import json
import subprocess

from .config import ROOT

RECORD = ROOT / "results/test_opened.json"


class TestLocked(RuntimeError):
    __test__ = False


def _git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def open_test(record=RECORD, git=_git):
    if record.exists():
        raise TestLocked(f"test years were already opened: {record.read_text(encoding='utf-8')}")
    try:
        tag = git("rev-parse", "prereg^{commit}")
    except subprocess.CalledProcessError:
        raise TestLocked("no 'prereg' git tag: commit and tag the hypotheses first") from None
    if git("status", "--porcelain", "--untracked-files=no"):
        raise TestLocked("uncommitted changes: commit before opening the test years")
    if git("diff", "--name-only", "prereg", "HEAD", "--", "configs", "src/sailabdesk"):
        raise TestLocked("study code changed after pre-registration: re-tag and record a deviation")
    record.parent.mkdir(exist_ok=True)
    info = {"opened": datetime.datetime.now().isoformat(timespec="seconds"), "prereg_commit": tag,
            "config_sha256": hashlib.sha256((ROOT / "configs/default.yaml").read_bytes()).hexdigest()}
    record.write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info
