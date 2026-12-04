"""YAML configuration with override files (test case T8: change k, chunk size, threshold, model... with no code edit)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def deep_update(base: dict, new: dict) -> dict:
    """Recursively merge `new` into `base` (in place) and return it. Dicts merge; other values, lists included, are replaced."""
    for k, v in (new or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_update(base[k], v)
        else:
            base[k] = v
    return base


def load_config(*override_files: str | Path) -> dict:
    """Load config.yaml, then apply each override file in order (relative paths are taken from the project root)."""
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    for f in override_files:
        if f:
            p = Path(f)
            p = p if p.is_absolute() else ROOT / p
            deep_update(cfg, yaml.safe_load(p.read_text()))
    return cfg


def diff_config(cfg: dict, base: dict | None = None, prefix: str = "") -> dict:
    """Flat dict of settings that differ from config.yaml (for the experiment log)."""
    base = base if base is not None else yaml.safe_load((ROOT / "config.yaml").read_text())
    out = {}
    for k, v in cfg.items():
        if isinstance(v, dict):
            out.update(diff_config(v, base.get(k, {}), f"{prefix}{k}."))
        elif base.get(k) != v:
            out[f"{prefix}{k}"] = v
    return out


def config_hash(cfg: dict) -> str:
    """Short stable fingerprint of a full configuration, written to the query log."""
    return hashlib.sha1(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:8]
