# Appendix C. Contribution record (Group G8, M2)

Drafted on 2026-12-05 from the git history, `ATTRIBUTION.md` and the notebook. Cells marked **TO CONFIRM** hold facts only the group knows; each member must check their own rows before submission.

| Component | Owner | What was done | Reviewer | Outcome | Evidence |
|---|---|---|---|---|---|
| Data pipeline (`data.py`), evaluation harness (`evaluate.py`, `metrics.py`, `evalset.py`, `scoring.py`) | Abdullah Al-Sharafi (M1 plan) | Code generated with Claude Code (see `ATTRIBUTION.md`); **TO CONFIRM** who ran the session and what the owner changed by hand | **TO CONFIRM** | In the final system | commits `47e57a9`, `143ca94` |
| Retrieval (`retrieve.py`) | Yousef Roudani (M1 plan) | Code generated with Claude Code; **TO CONFIRM** hand changes | **TO CONFIRM** | Hybrid BM25 + dense with reranker chosen (E3, E4) | commits `47e57a9`, `143ca94` |
| Response generation (`respond.py`, `pipeline.py`) | Omar Ahmed AL-Hamimi (M1 plan) | Code generated with Claude Code; **TO CONFIRM** hand changes | **TO CONFIRM** | Extractive answers, decline and clarify rules | commits `47e57a9`, `143ca94` |
| Evaluation questions Q001-Q013 | Group (M1) | Written and checked for M1 | **TO CONFIRM** | In `data/eval/` | `data/eval/eval_source.py` |
| Evaluation questions Q014-Q100 | AI draft (Claude Code) | Questions, reference answers, gold pages, key facts | Abdullah Al-Sharafi (see verification notes) | Evidence and reference answers confirmed against the PDFs; `checked_by` not yet filled | `appendices/verification_notes.md` |
| Experiments, EC7 line repair, notebook and README update ("v2") | Yousef Roudani (committer) | Re-ran dev experiments and the final test run; added EC5-EC7 | **TO CONFIRM** | EC7 adopted | commit `143ca94` |
| Correctness scoring, Scorer A (50 test answers) | Abdullah Al-Sharafi | Scored 0/1/2 with Claude Code as an assistant; re-scored the 11 answers changed by EC7 | Scorer B (settling pending) | 36 scored 2, 5 scored 1, 9 scored 0 | commit `4fced2b` and the commit adding this file |
| Correctness scoring, Scorer B | **TO CONFIRM** | 17 of 50 rows filled so far | - | Pending | commit `143ca94` |
| T7 evidence check, Scorer A (20 answers) | Abdullah Al-Sharafi | Quoted text of each answer searched on its cited pages, with Claude Code as an assistant | Scorer B (pending) | 20 of 20 supported | `outputs/scoring/final__test_T7_evidence_sheet.csv` |
| Notebook check and verification of AI-written work | Abdullah Al-Sharafi | Notebook claims compared with the logs; evaluation set compared with the PDFs, with Claude Code as an assistant | **TO CONFIRM** | 8 problems listed | `appendices/verification_notes.md` |
| Learning reflections (Appendix D) | Each member | Not written yet | - | Pending | - |

Git history: https://github.com/YR973/NLP-Chatbot/commits/main
