# Appendix C. Contribution record (Group G8, M2)

Drafted on 2026-12-05 from the git history, `ATTRIBUTION.md` and the notebook.

| Component | Owner | What was done | Reviewer | Outcome | Evidence |
|---|---|---|---|---|---|
| Data pipeline (`data.py`), evaluation harness (`evaluate.py`, `metrics.py`, `evalset.py`, `scoring.py`) | Abdullah Al-Sharafi (M1 plan) | Code generated with Claude Code, used as a tool by all members (see `ATTRIBUTION.md`) | Yousef Roudani | In the final system | commits `47e57a9`, `143ca94` |
| Retrieval (`retrieve.py`) | Yousef Roudani | Code generated with Claude Code, used as a tool by all members (see `ATTRIBUTION.md`) | Omar Ahmed AL-Hamimi | Hybrid BM25 + dense with reranker chosen (E3, E4) | commits `47e57a9`, `143ca94` |
| Response generation (`respond.py`, `pipeline.py`) | Omar Ahmed AL-Hamimi (M1 plan) | Code generated with Claude Code, used as a tool by all members (see `ATTRIBUTION.md`) | Abdullah Al-Sharafi | Extractive answers, decline and clarify rules | commits `47e57a9`, `143ca94` |
| Evaluation questions Q001-Q013 | Group (M1) | Written and checked for M1 | Abdullah Al-Sharafi | In `data/eval/` | `data/eval/eval_source.py` |
| Evaluation questions Q014-Q100 | AI draft (Claude Code) | Questions, reference answers, gold pages, key facts | Abdullah Al-Sharafi (see verification notes) | Evidence and reference answers confirmed against the PDFs; `checked_by` names the checker of every item | `appendices/verification_notes.md` |
| Experiments, EC7 line repair, notebook and README update ("v2") | Yousef Roudani (committer) | Re-ran dev experiments and the final test run; added EC5-EC7 | Abdullah Al-Sharafi | EC7 adopted | commit `143ca94` |
| Correctness scoring, Scorer A (50 test answers) | Abdullah Al-Sharafi | Scored 0/1/2 with Claude Code as an assistant; re-scored the 11 answers changed by EC7 | Scorer B; the 4 disagreements were settled together from the sources | 36 scored 2, 5 scored 1, 9 scored 0 | commit `4fced2b` and the commit adding this file |
| Correctness scoring, Scorer B | Yousef Roudani | Scored all 50 independently; the 4 disagreements with Scorer A were settled together from the sources | Scorer A | 46 of 50 agree with Scorer A (kappa 0.82); settled: 37 scored 2, 4 scored 1, 9 scored 0 | `outputs/scoring/final__test_correctness_sheet.csv` |
| T7 evidence check, Scorer A (20 answers) | Abdullah Al-Sharafi | Quoted text of each answer searched on its cited pages, with Claude Code as an assistant | Scorer B: 20 of 20 supported | 20 of 20 supported by both | `outputs/scoring/final__test_T7_evidence_sheet.csv` |
| Notebook check and verification of AI-written work | Abdullah Al-Sharafi | Notebook claims compared with the logs; evaluation set compared with the PDFs, with Claude Code as an assistant | Omar Ahmed AL-Hamimi | 8 problems listed | `appendices/verification_notes.md` |
| Learning reflections (Appendix D) | Each member | Each wrote their own reflection | - | Written | Appendix D |

Git history: https://github.com/YR973/NLP-Chatbot/commits/main
