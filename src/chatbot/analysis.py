"""Failure analysis: label every non-perfect item with a cause by explicit, documented rules (owner: evaluation harness).

Rules, applied in this order to the scored row of one question:
  wrong refusal      expected 'answer' but the bot declined / asked a question
  missed decline     expected 'decline' but the bot answered or asked a question
  missed clarify     expected 'clarify' (T4) but the bot did not ask a clarifying question
  retrieval miss     answerable, no gold (or alternative gold) page in the top-5 passages
  ranking error      gold page retrieved but not at rank 1 and the answer lacks key facts
  incomplete answer  gold page at rank 1, but the extracted sentences miss a key fact (extraction or chunk boundary)
  citation mismatch  all key facts present, but no cited passage is on a gold page
  other              not fully correct for none of the reasons above
T4 answers given after the clarification are labelled by the same retrieval and answer rules.
Cause labels are automatic; the examples discussed in the notebook were read by hand.
"""
from __future__ import annotations

import pandas as pd


def failure_cause(r: pd.Series) -> str | None:
    """Return the first matching cause label for one scored row, or None if the item passed."""
    exp, first, final = r.expected_behaviour, r.first_behaviour, r.final_behaviour
    if exp == "answer" and first != "answer":
        return "wrong refusal (declined/clarified an answerable question)"
    if exp == "decline" and final != "decline":
        return "missed decline (answered an out-of-scope question)"
    if exp == "clarify" and first != "clarify":
        return "missed clarification (answered an ambiguous question directly)"
    if not r.answerable:
        return None
    perfect = r.auto_score == 2
    if perfect:
        return None
    if r["recall@5"] == 0:
        return "retrieval miss (gold page not in top 5)"
    if r["recall@1"] == 0 and r.key_fact_cov < 1:
        return "ranking error (gold page below rank 1)"
    if r.key_fact_cov < 1:
        return "incomplete answer (right passage, key fact not in extracted sentences)"
    if r.citation_hit == 0:
        return "citation mismatch (answer correct but cited passage is not a gold page)"
    return "other"


def label_failures(scored: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of a scored run with a `failure_cause` column."""
    out = scored.copy()
    out["failure_cause"] = out.apply(failure_cause, axis=1)
    return out
