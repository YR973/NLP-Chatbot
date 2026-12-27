# COMP5606 Fall 2026 - Group G8 - Local football-rules chatbot

An English, fully local assistant for the **IFAB *Laws of the Game 2026/27*** (S1) and *Circular no. 32* (S3);
the IFAB *Football Rules - simplified Laws* (S2) was tested and dropped. It retrieves passages, answers with extracted sentences and cites **source, Law, section and page**
(e.g. `S1, Law 11 - Offside, §4, p. 111`), asks one clarifying question when a detail is missing, and declines out-of-scope questions.
It explains the Laws; it is not an official decision maker (the referee's decision is final).

* Repository: https://github.com/YR973/NLP-Chatbot (branch `main`)
* Final notebook, all experiments and results by section: **`chatbot_final.ipynb`** (the version submitted at M2 is `chatbot_M2_football.ipynb` on GitHub)
* Attribution register (incl. disclosure that Claude Code wrote the M2 code and drafted 87 eval questions): **`ATTRIBUTION.md`**
* Appendices, all inside the notebook: A experiment log (also `outputs/experiment_log.csv`), B attribution register, C contribution record,
  D learning reflections; the group's checks of the notebook and evaluation set are in `appendices/verification_notes.md`

## Hardware and versions (what the reported numbers were produced on)
Apple **M4 (10 cores), 16 GB RAM**, macOS (Darwin 27), **CPU only** (no GPU/MPS used), Python **3.14.5**, PyTorch 2.15.0,
sentence-transformers 6.3.0. All pinned versions: `requirements.txt`. (M1's feasibility demo ran on a Windows laptop; the demo
machine for M3 must be stated again if it differs.)

## Setup (needs the network once)
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/download_models.py        # saves 3 small models (about 430 MB) under models/ (git-ignored)
```
The source PDFs (S1, S2, S3) are in `data/corpus/`. They are IFAB's copyright, so keep this repository private. If one is missing, the first run downloads it
from IFAB's sites and checks its SHA-256 (links in `src/chatbot/data.py`); that needs the network once.

## Data preparation (rebuild the corpus)
```bash
.venv/bin/python -m src.chatbot.data                 # downloads missing PDFs, then PDFs -> data/processed/pages*.jsonl (printed pages, running headers removed)
.venv/bin/python -m src.chatbot.evalset build        # data/eval/eval_source.py -> dev.csv, test.csv
.venv/bin/python -m src.chatbot.evalset validate     # structure + automatic evidence check of every gold page
.venv/bin/python -m src.chatbot.evalset verify       # frozen test set unchanged? (hash in data/eval/test_frozen.json)
```
Chunks are rebuilt in memory from `pages.jsonl` by the config (`chunking:` block in `config.yaml`).

## Launch
```bash
.venv/bin/python cli.py                      # interactive command-line chatbot
.venv/bin/python cli.py --assert-offline -q "How far must opponents be at a corner kick?"
```
Every query is appended to `outputs/logs/queries.jsonl` (retrieved passage IDs, answer, seconds) - test case T9.

## Evaluation
```bash
scripts/run_dev_experiments.sh                                   # all dev experiments (keeps test rows of the log) -> outputs/experiment_log.csv (about 6-8 min)
scripts/run_test.sh          # baseline, design_v1, final_lines (original M2 final) and final on the FROZEN test split, once each, under --assert-offline (about 1 min)
.venv/bin/jupyter nbconvert --to notebook --execute --inplace chatbot_final.ipynb
```
Raw outputs (every question, answer, retrieved IDs, scores): `outputs/runs/<name>__<split>.jsonl` and `..._scored.csv`.
**Configuration change (T8):** every experiment is a small YAML override in `configs/`; change `k`, chunk size, threshold or sources
with `--config configs/your.yaml` and no code edit; the change is logged in `outputs/experiment_log.csv` (`config_changes` column).

## Offline check (Rule 1)
* `--assert-offline` installs a guard (`src/chatbot/offline.py`) that raises on non-loopback `socket.connect` calls and DNS lookups (not a full network block) and sets
  `HF_HUB_OFFLINE=1`; the final test evaluations were run under it (`offline_guard_blocked_calls` = 0 in `outputs/experiment_log.csv`; the notebook also runs under it from Section 2 onward).
* This is evidence about the Python process, **not** a substitute for the real demo condition. **Before M3, switch Wi-Fi off and run
  `cli.py` from a clean start** (T10) and tick it off here: `[done] done by yousef on 2026-12-05`.

## Evaluation data and the frozen test set
`data/eval/dev.csv` (50) and `data/eval/test.csv` (50): T1 40, T2 20, T3 15, T4 10, T5 10, T6 5 across both. Paraphrases stay in the
same split as their original. `data/eval/test_frozen.json` holds the freeze date and SHA-256, and `run_experiment --split test` refuses to run
if the file changed. All tuning used `dev.csv` only, with one exception: **EC7** (repair of PDF lines whose letters were interleaved) was found and
adopted **after** the first test run, and test results of it and of the alternatives tried (EC5, EC6, shorter answers) were seen before the choice.
EC7 was chosen as the smallest change (it edits only the 184 broken lines), not for its test score. The original final system's test result is kept
as the `final_lines` row of `outputs/experiment_log.csv`; the final system was then run once more on test. Gold labels are **pages** (`S1:109`), not chunk IDs, so chunking
experiments stay comparable. `alt_gold_pages` (S2/S3 pages that repeat the fact) are **auto-suggested** by a deterministic rule.

**Freeze dates.** The test set was frozen on 2026-11-15, before any test run. It was frozen again on 2026-12-05, after the test runs, only to record
in `checked_by` which member hand-checked each test item; no question, answer or label changed, and the earlier hashes are kept in `test_frozen.json`.

## Human checks
1. **Hand-check of the evaluation set against the PDFs** (`checked_by`): done for the 50 test items (Yousef Roudani Q015-Q046,
   Abdullah Al-Sharafi Q047-Q077, Omar Ahmed AL-Hamimi Q078-Q100) and for all 50 dev items, including the M2 fields of Q001-Q013
   (gold pages, evidence, key facts, the rewritten Q009/Q010 answers), checked by their M1 checkers.
2. **Human scoring of the final test outputs:** done. Two scorers filled `scorer_A` / `scorer_B` (0/1/2) in `outputs/scoring/final__test_correctness_sheet.csv`
   and settled the 4 disagreements from the sources in `settled_score`; both did the **T7** evidence check (20 answers). Scorer A used Claude Code as an
   assistant (disclosed in `ATTRIBUTION.md`). Results in notebook Section 11. The `auto_score`/`key_fact_cov` columns are an automatic proxy and **not**
   human judgement. `make_sheets` never overwrites typed scores; it clears a score only if that question's answer has changed, and lists those questions.
3. Contribution record and learning reflections: done (notebook Appendices C and D). The Wi-Fi-off T10 run was done on 2026-12-05 (above). **Still open:** spot-check `alt_gold_pages`.

## Deviations from the M1 plan (decisions, with reasons)
* **No generative LLM** (M1 planned Llama 3.2 3B via Ollama). Decided by the group at M2: extractive answers only: the spec allows
  full marks without an LLM, every claim stays traceable to a cited page, and nothing large has to be installed. The cost is
  low EM/ROUGE against the free-text references (answers are quoted sentences), and answers that can be long, start mid-sentence or quote
  weakly matching sentences when retrieval misses (cause and example in notebook section 12).
* S2 and S3 were added to the corpus (M1 loaded S1 only); an experiment (E6) measures their effect.
* The double-page S1 PDF is split into printed pages (page n of the PDF holds printed pages 2n-2 and 2n-1).
* Hardware is the Apple M4 machine above, not M1's Windows laptop.

## Repository layout
```
config.yaml, configs/        default (improved) configuration and one override file per experiment
cli.py                       command-line chatbot            scripts/   download_models.py, run_dev_experiments.sh
src/chatbot/                 data, retrieve, respond, pipeline, metrics, evaluate, evalset, scoring, offline, run_experiment
data/corpus/                 S1, S2, S3 PDFs                 data/processed/  pages.jsonl (built from the PDFs, not committed)
data/eval/                   eval_source.py (master), dev.csv, test.csv, test_frozen.json
outputs/                     experiment_log.csv, runs/ (raw outputs), logs/final__test.jsonl (query log), scoring/ (human sheets)
appendices/                  contribution_record.md and verification_notes.md (the report's appendices A-D are in the notebook)
```

This branch holds only the M2 deliverables. The M1 notebook, code guide, unit checks and notebook builder, some of which `ATTRIBUTION.md` mentions, are on branch `m2-chatbot`.
