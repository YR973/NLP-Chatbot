"""Run one configuration on a split, save raw outputs + metrics, and append to outputs/experiment_log.csv (T8: no code edit needed).

  python -m src.chatbot.run_experiment --config configs/baseline.yaml --split dev --note "baseline"
  python -m src.chatbot.run_experiment --config configs/exp_k3.yaml  --split dev [--assert-offline]
"""
from __future__ import annotations

import argparse
import json

from . import offline


def main(argv=None):
    """
    Command-line entry: load config, answer one split, score it, save outputs and append to the experiment log.

    The guard is installed before the model libraries are imported, hence the late imports.
    Test runs first check that test.csv still matches its frozen hash.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", nargs="*", default=[], help="override YAML file(s) applied on top of config.yaml")
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--name", default=None)
    ap.add_argument("--note", default="")
    ap.add_argument("--assert-offline", action="store_true", help="block all non-loopback network connections")
    ap.add_argument("--no-bert", action="store_true")
    a = ap.parse_args(argv)
    if a.assert_offline:
        offline.install()
    from .config import diff_config, load_config
    from .evaluate import aggregate, load_split, log_experiment, run_items, save_run, score_run
    from .pipeline import Chatbot
    cfg = load_config(*a.config)
    name = a.name or cfg["name"]
    if a.split == "test":
        from .evalset import verify_frozen
        assert verify_frozen(), "test.csv changed after it was frozen!"
    df = load_split(a.split)
    bot = Chatbot(cfg, log_path=f"outputs/logs/{name}__{a.split}.jsonl")
    recs = run_items(bot, df, name, a.split)
    scored = score_run(recs, df, cfg["paths"]["bertscore_model"], do_bert=not a.no_bert)
    metrics = aggregate(scored)
    if a.assert_offline:
        metrics["offline_guard_blocked_calls"] = len(offline.blocked_attempts)
    save_run(name, a.split, recs, scored)
    log_experiment(name, a.split, diff_config(cfg), metrics, a.note)
    print(json.dumps({"name": name, "split": a.split, **metrics}, indent=1))


if __name__ == "__main__":
    main()
