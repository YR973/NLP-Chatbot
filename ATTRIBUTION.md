# Attribution register (Rule 2)

This register is for the group to check and sign off. Every student must be able to explain every row.

## 1. Generative AI use (disclosed)

**Claude Code (Anthropic; model "Claude Sonnet 5.5", run through the Claude Code app) was used as a tool by all members, for generating the code of this project.** Specifically it wrote:

| What | Where | Group must verify |
|---|---|---|
| Data pipeline: spread splitting, header cleaning, Law/section chunking | `src/chatbot/data.py` | page numbers/citations on 10+ pages against the PDF |
| Retrievers (TF-IDF, BM25, dense, RRF hybrid, cross-encoder rerank) | `src/chatbot/retrieve.py` | that each member can explain RRF and the cross-encoder |
| Response logic: scope list, clarification rules, follow-up rewrite, query expansion, extractive answer | `src/chatbot/respond.py`, `pipeline.py` | rule lists are hand-written heuristics, not learned |
| Metrics and evaluation harness, experiment runner, offline guard, CLI | `metrics.py`, `evaluate.py`, `run_experiment.py`, `offline.py`, `cli.py` | re-compute 3 metrics by hand on toy data |
| **87 of the 100 evaluation questions** (Q014-Q100), reference answers, gold pages, evidence phrases, key facts | `data/eval/eval_source.py` | **every item checked against the PDF by a member (see `checked_by`): done for all 100 items** |
| Scoring sheets, kappa code | `src/chatbot/scoring.py` | fill the sheets by hand |
| Docstrings, code comments and the code guide (added 2026-12-01, a later session; comments only, no code change) | `src/`, `scripts/`, `cli.py`, `tests/`, `docs/CODE_GUIDE.md` | read the guide against the code |
| Notebook, README, this register, appendix templates (filled in by the members) | `chatbot_M2_football.ipynb`, `README.md`, `appendices/` | read and edit |
| M3 additions: query trace, PDF download, optional `exclude_laws` setting and its experiments, change log, final notebook sections | `scripts/trace_query.py`, `data.py`, `pipeline.py`, `configs/m3_no_law_changes.yaml`, `CHANGELOG.md`, `chatbot_final.ipynb` | read and explain each |

The 13 questions Q001-Q013 were written and checked by the group for M1 (M1 had marked them `ai_drafted=True`; `written_by` is kept as submitted).
**At M2 the AI added gold pages, evidence phrases, key facts, clarification replies and rewrote the reference answers of Q009 and Q010, and their M1 checkers checked these M2 fields on 2026-12-05 (`checked_by` names them).**

The chatbot and its automatic evaluation use no online model at any point.

**Human scoring and checks.** Two members scored the 50 final test answers independently and settled the 4 disagreements together from the source pages.
Scorer A (Abdullah Al-Sharafi) used Claude Code as an assistant for the correctness scores and the T7 evidence check; Scorer B (Yousef Roudani) scored by hand.
Claude Code is an online model, so Scorer A's scores are not purely human judgements; they are reported with this disclosure. The checks of the notebook and
the evaluation set in `appendices/verification_notes.md` were also made with Claude Code as an assistant.
**The learning reflections (notebook Appendix D) were written by each member, and the contribution record (Appendix C) was completed by the group.**

## 2. Reused open-source software and models

| Component | Use | Licence | Cited in |
|---|---|---|---|
| sentence-transformers 6.x | dense embeddings and CrossEncoder wrapper (pattern from sbert.net "Retrieve & Re-Rank") | Apache-2.0 | `retrieve.py` |
| `sentence-transformers/all-MiniLM-L6-v2` | embeddings, 22M params, fp32 | Apache-2.0 | `config.yaml` |
| `cross-encoder/ms-marco-MiniLM-L-6-v2` | reranking, confidence score, sentence scoring; 22M params, fp32 | Apache-2.0 | `config.yaml` |
| `distilbert-base-uncased` | BERTScore backbone (6 layers), 66M params, fp32 | Apache-2.0 | `metrics.py` |
| `rank_bm25` | BM25Okapi | Apache-2.0 | `retrieve.py` |
| scikit-learn | TF-IDF (settings from the instructor's M1 template), cosine, Cohen's kappa | BSD-3 | `retrieve.py`, `metrics.py` |
| `rouge-score`, `bert-score` | ROUGE-L, BERTScore | Apache-2.0, MIT | `metrics.py` |
| pdfplumber, pypdf | PDF text extraction (pdfplumber crops the double-page spreads) | MIT, BSD-3 | `data.py` |
| NLTK PorterStemmer | light stemming for BM25 (no data download needed) | Apache-2.0 | `retrieve.py` |
| PyTorch, pandas, numpy, psutil, PyYAML, nbformat/nbconvert | infrastructure | BSD/MIT | - |
| SQuAD EM/F1 normalisation | re-implemented from Rajpurkar et al. (2016) | - | `metrics.py` |

Exact versions: `requirements.txt` (`pip freeze`). **No generative LLM is used** (see README, "Deviations from M1").

## 3. Source documents (see the inventory table in the notebook)

S1 IFAB *Laws of the Game 2026/27* (double-page PDF), S2 IFAB *Football Rules - simplified Laws of the Game by category 2026/27*,
S3 IFAB *Circular no. 32* (140th AGM decisions, 31 March 2026). Downloaded from theifab.com; used locally for coursework only and
not redistributed: the PDFs are in `data/corpus/` of a private course repository (remove them before making it public). If one is missing, `src/chatbot/data.py` downloads it from IFAB's own sites.
