from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]


def load(path=None):
    cfg = yaml.safe_load(Path(path or ROOT / "configs/default.yaml").read_text(encoding="utf-8"))
    d = Path(cfg["data_dir"])
    cfg["data_dir"] = d if d.is_absolute() else ROOT / d
    (cfg["data_dir"] / "raw").mkdir(parents=True, exist_ok=True)
    return cfg
