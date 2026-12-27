# Verification of the notebook and of the AI-written work (M2)

Checked on 2026-12-05 by Abdullah Al-Sharafi, with Claude Code used as an assistant for the checks. State checked: commit `0a114f3` (after "v2").

The notebook was read and checked against the files in the repository and against the three source PDFs. It was **not re-executed** (that needs the local models and the M4 machine), so anything that only a re-run can show is listed under "Not checked".

## 1. What was checked and holds

| Check | How | Result |
|---|---|---|
| Evidence phrases of the evaluation set | Text of every gold page extracted again from the PDFs with a separate script (not `data.py`), each phrase searched on its gold pages | all phrases of the 90 answerable items found |
| Reference answers of the evaluation set | Each reference answer read against the text around its evidence on the gold page | all 90 supported by the source |
| Frozen test set | SHA-256 of the committed `data/eval/test.csv` | equals the hash in `test_frozen.json` |
| Section 6 numbers and the M1-target table | Compared with the `baseline` and `final` test rows of `outputs/experiment_log.csv` | agree |
| Section 7 table and findings (E1-E7) | Compared with the dev rows of the log | agree |
| Section 8 (EC1-EC4) | Compared with the dev rows of the log | agree; "two more fully correct" = 28 to 30 of 45 |
| Section 9 table (T1-T6) | Recomputed from the proxy column of the correctness sheet | agree (80%, 50%, 71%, 40%, 100%) |
| Section 10: "the same 14 items fail" | Items with proxy score below 2 in `final_lines__test_scored.csv` and in the sheet | same 14 question ids |
| Section 12: EC7 numbers | Log rows `final_lines` and `final`, dev and test | agree (dev 33 to 32, test 31 to 31, Recall@1 0.756 to 0.711) |
| Section 12: "6 of 44 test answers" scrambled | Counted by reading the `final_lines` test answers | 6 |
| Citations of the final test answers | Every answered row of the correctness sheet: quoted text searched on the cited pages | all quoted text is on the cited pages; the only gaps are the joins between quoted fragments |

## 2. Problems found

1. **Section 10 calls Q041 a correct answer; it is not.** "Where can a goal kick be taken from?" is answered with the free-kick rule from p. 131 and a goal-kick sentence from p. 146. The sentence that answers it ("kicked from any point within the goal area", p. 145) is not quoted. The automatic label "citation mismatch (answer correct ...)" is also wrong for Q047, which the text of Section 10 already says.
2. **The final system's raw test outputs are not in the repository.** `outputs/runs/final__test.jsonl`, `final__test_scored.csv` and `outputs/logs/final__test.jsonl` are missing; only the `final_lines` files are there. The README says every run's raw outputs are in `outputs/runs/`.
3. **`appendices/` did not exist on `main`.** The README and notebook Appendix C and D point to templates in it.
4. **The frozen-test check fails on a Windows checkout.** With git's `core.autocrlf=true`, `test.csv` is checked out with CRLF line endings, its hash changes, and `run_experiment --split test` would refuse to run. A `.gitattributes` line such as `*.csv -text` would prevent this.
5. **Scorer A scores had been carried over to answers that changed.** After EC7, 11 test answers differ from the ones first scored, but the sheet in "v2" still held the old `scorer_A` values. All 11 were scored again; two changed (Q063 0 to 2, Q087 1 to 0). An empty row at the end of the sheet was removed.
6. **The proxy and Scorer A disagree on 8 of the 45 answerable test items.** Scorer A: 36 scored 2, 5 scored 1, 9 scored 0 over all 50 rows.
7. **Statements that are no longer accurate.** The README ("nothing below was done by the AI"), `ATTRIBUTION.md` ("all human scores are NOT written by the AI") and `scoring.py` say no AI was involved in scoring. Scorer A's scores and these checks were made with Claude Code as an assistant. The group must either re-score by hand or correct these statements.
8. Minor: the saved output of the T10 cell shows a personal file path, and the last notebook cell ends with a `KeyboardInterrupt` traceback.

## 3. Still open

- Section 11 stays PENDING: `scorer_B` has 17 of 50 rows, `settled_score` none, and the T7 sheet has no Scorer B column filled. On the 17 rows scored by both, A and B agree on 15; they differ on Q041 (A 0, B 1) and Q057 (A 1, B 2).
- `checked_by` is still `PENDING` in the evaluation set. Filling it in `test.csv` changes the file hash, so the test set must be frozen again afterwards.

## 4. Not checked

- The notebook was not re-run, so latency, memory and the live outputs are taken as saved.
- "184 of 6,721 lines" and "84 Laws pages" (EC7), "53% vs 42% of dev answers" (E4) and "about five times longer than the references" (Section 12).
- `alt_gold_pages` were not spot-checked.
- The dev answers of the final system with EC7 were not scored by hand.

## 5. Update: status after the fixes (2026-12-05, later the same day)

The notes above describe commit `0a114f3`. Since then:

| Item above | Status |
|---|---|
| Problem 1 (Q041 called correct) | Fixed: Section 10 now says Q041 is wrong (settled human score 0). |
| Problem 2 (final raw test outputs missing) | Fixed: `outputs/runs/final__test.jsonl`, `final__test_scored.csv` and `outputs/logs/final__test.jsonl` are committed. |
| Problem 3 (`appendices/` missing on `main`) | Fixed: `appendices/` exists; the contribution record and the learning reflections are also in the notebook (Appendices C and D). |
| Problem 4 (CRLF on Windows) | Fixed: `.gitattributes` has `*.csv -text`. |
| Problem 6 (proxy vs Scorer A) | Section 11 now compares the proxy with the settled human scores (they differ on 7 of 40 answerable items). |
| Problem 7 (statements that no AI was involved in scoring) | Corrected in `README.md` and `ATTRIBUTION.md`, which now disclose that Scorer A used Claude Code as an assistant; the `scoring.py` docstring was not changed. |
| Problem 8 (personal path, traceback) | Fixed: the T10 output shows a repo-relative path, and the notebook re-runs without errors. |
| Still open: Section 11 | Done: Scorer B scored all 50, the 4 disagreements were settled, both scorers did the T7 check. |
| Still open: `checked_by` | Done for all 100 items; the test set was frozen again on 2026-12-05 (only `checked_by` changed). |
| Not checked: "184 of 6,721 lines", "84 Laws pages", "53% vs 42%", "about five times longer" | Re-computed: 184 lines and 84 pages hold, but the total is 4,779 lines (corrected in Section 12); 53% vs 42% holds; answers are 5.2 times longer than the references on test. |
