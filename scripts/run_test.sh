#!/usr/bin/env bash
# The four runs on the FROZEN test split (each run once, all under the offline guard). Run AFTER the dev experiments are final.
# Refuses to run if data/eval/test.csv changed since it was frozen (see data/eval/test_frozen.json).
set -u; cd "$(dirname "$0")/.."; PY=.venv/bin/python
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name baseline --note "M1 design carried forward (FROZEN TEST, run once)" --config configs/baseline.yaml
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name design_v1 --note "stage-1 design incl. all error-driven changes (FROZEN TEST, run once)" --config configs/design_v1.yaml
# The original M2 final system (line-sorted S1 text) was run once as "final" on 2026-11-15; after EC7 was adopted
# (found after that run) the row and its files were renamed final_lines and the final system was run once more.
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name final_lines --note "ORIGINAL M2 final system (line-sorted S1 text) on the FROZEN TEST, run once before EC7" --config configs/final_lines.yaml
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name final --note "FINAL system = config.yaml incl. EC7 line repair (FROZEN TEST; re-run once after adopting EC7)"
