#!/usr/bin/env bash
# The three runs on the FROZEN test split (each run once, all under the offline guard). Run AFTER the dev experiments are final.
# Refuses to run if data/eval/test.csv changed since it was frozen (see data/eval/test_frozen.json).
set -u; cd "$(dirname "$0")/.."; PY=.venv/bin/python
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name baseline --note "M1 design carried forward (FROZEN TEST, run once)" --config configs/baseline.yaml
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name design_v1 --note "stage-1 design incl. all error-driven changes (FROZEN TEST, run once)" --config configs/design_v1.yaml
$PY -W ignore -m src.chatbot.run_experiment --split test --assert-offline --name final --note "FINAL system = config.yaml (FROZEN TEST, run once, offline guard)"
