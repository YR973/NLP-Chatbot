#!/usr/bin/env bash
# Reproduces outputs/experiment_log.csv on the DEV split (test case T8: every row is a config file, no code edit).
# Stage 1: controlled experiments + error-driven changes, all relative to configs/design_v1.yaml.  Stage 2: final config + ablations.
set -u; cd "$(dirname "$0")/.."; PY=.venv/bin/python
# remove only DEV artefacts, never the frozen-test runs (scripts/run_test.sh)
rm -f outputs/runs/*__dev* outputs/logs/*__dev*
if [ -f outputs/experiment_log.csv ]; then $PY - <<'PYEOF'
import pandas as pd
d = pd.read_csv("outputs/experiment_log.csv"); d[d.split != "dev"].to_csv("outputs/experiment_log.csv", index=False)
PYEOF
fi
run() { name="$1"; note="$2"; shift 2; out=$($PY -W ignore -m src.chatbot.run_experiment --split dev --name "$name" --note "$note" "$@" 2>&1) || { echo "FAILED: $name"; echo "$out" | tail -5; return; }; echo "$out" | grep -E '"(name|recall@1|mrr|auto_fully_correct|f1)"' | tr -d '\n'; echo; }
V1='--config configs/design_v1.yaml'
run baseline 'M1 design carried forward: fixed chunks + TF-IDF + whole top passage' --config configs/baseline.yaml
run improved_v0 'design v1 before the error-driven changes' $V1 configs/improved_v0.yaml
run ec1_section_gap 'v0 + error-driven change 1 (tolerate missed numbered headings)' $V1 configs/improved_v0.yaml configs/ec1_section_gap.yaml
run ec2_expand_neighbors 'v0 + error-driven change 2 (keep neighbours of best sentence)' $V1 configs/improved_v0.yaml configs/ec2_expand_neighbors.yaml
run ec3_query_expansion 'v0 + error-driven change 3 (colloquial query expansion)' $V1 configs/improved_v0.yaml configs/ec3_query_expansion.yaml
run ec4_case_split 'v0 + error-driven change 4 (case-split clarification)' $V1 configs/improved_v0.yaml configs/ec4_case_split.yaml
run design_v1 'design v1 = v0 + all four error-driven changes' $V1
run exp_chunk_fixed 'E1 chunking: Law/sub-heading sections -> fixed 150-word page chunks' $V1 configs/exp_chunk_fixed.yaml
run exp_no_heading 'E2 chunking: no Law-N-title-section prefix on indexed text' $V1 configs/exp_no_heading.yaml
run exp_ret_tfidf 'E3 retrieval method (rerank off): TF-IDF' $V1 configs/exp_ret_tfidf.yaml
run exp_ret_bm25 'E3 retrieval method (rerank off): BM25' $V1 configs/exp_ret_bm25.yaml
run exp_ret_dense 'E3 retrieval method (rerank off): dense MiniLM' $V1 configs/exp_ret_dense.yaml
run exp_ret_hybrid 'E3 retrieval method (rerank off): hybrid BM25+dense (RRF), also the reranker-off row of E4' $V1 configs/exp_ret_hybrid.yaml
run exp_k3 'E5 number of passages k=3 (final k=5)' $V1 configs/exp_k3.yaml
run exp_k8 'E5 number of passages k=8 (final k=5)' $V1 configs/exp_k8.yaml
run exp_src_s1s3 'E6 sources: drop the simplified rules S2' $V1 configs/exp_src_s1s3.yaml
run exp_src_s1 'E6 sources: S1 (Laws) only, as in M1' $V1 configs/exp_src_s1.yaml
run exp_thr_none 'decline gate sweep (scope lexicon off)' $V1 configs/exp_thr_none.yaml
run exp_thr_m4 'decline gate sweep (scope lexicon off)' $V1 configs/exp_thr_m4.yaml
run exp_thr_0 'decline gate sweep (scope lexicon off)' $V1 configs/exp_thr_0.yaml
run exp_thr_2 'decline gate sweep (scope lexicon off)' $V1 configs/exp_thr_2.yaml
run exp_thr_4 'decline gate sweep (scope lexicon off)' $V1 configs/exp_thr_4.yaml
run exp_thr_6 'decline gate sweep (scope lexicon off)' $V1 configs/exp_thr_6.yaml
# ---- stage 2: adopt dev winners (config.yaml) and ablate
run final 'FINAL system = config.yaml (fixed chunks, S1+S3, hybrid+rerank, expand neighbours, case-split rule)'
run final_no_expand 'final minus neighbour expansion' --config configs/final_no_expand.yaml
run final_no_casesplit 'final minus case-split rule' --config configs/final_no_casesplit.yaml
# ---- after the frozen test run: error-driven change 5, found with a live-demo question (not adopted)
run ec5_text_flow 'final + error-driven change 5 (S1 text in PDF reading order; found with a live-demo question after the test run)' --config configs/ec5_text_flow.yaml
run final_qexp 'final plus colloquial query expansion' --config configs/final_qexp.yaml
run final_section 'final with Law/section chunking' --config configs/final_section.yaml
