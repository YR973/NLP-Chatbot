"""Human-scoring sheets, Cohen's kappa and the T7 evidence check (owner: evaluation harness).

The group must fill the sheets by hand: nothing here invents human scores. Until `scorer_A` and `scorer_B` are filled the
functions return None and the notebook prints "pending".
  correctness: 0 = wrong, 1 = partly correct, 2 = correct and complete (spec Section 2.3)
  T7 evidence: 1 = the cited passage really contains the claim, 0 = it does not
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ROOT
from .metrics import cohen_kappa

SCORE_DIR = ROOT / "outputs" / "scoring"


# Columns typed by people; regeneration must carry them over.
HUMAN_COLS_CORRECT = ["scorer_A", "scorer_B", "settled_score", "notes"]
HUMAN_COLS_T7 = ["scorer_A_claim_supported", "scorer_B_claim_supported", "notes"]


def _keep_human(new: pd.DataFrame, path, cols) -> pd.DataFrame:
    """Re-running the notebook must never erase what the group typed: copy existing human columns back in by qid."""
    if path.exists():
        old = pd.read_csv(path, keep_default_na=False, dtype=str).set_index("qid")
        for c in cols:
            if c in old.columns:
                new[c] = [old[c].get(q, "") for q in new["qid"]]
    return new


def make_sheets(run: str, split: str = "test", n_t7: int = 20, seed: int = 5606) -> dict:
    """
    Create or refresh the two human-scoring sheets for a saved run and return their paths.

    The correctness sheet has one row per question. The T7 sheet has a seeded random sample of up to
    n_t7 answered factual questions. Typed human columns are preserved by question id; if the run
    changes, check that old scores still refer to the answer now shown.
    """
    SCORE_DIR.mkdir(parents=True, exist_ok=True)
    scored = pd.read_csv(ROOT / "outputs" / "runs" / f"{run}__{split}_scored.csv", keep_default_na=False)
    ev = pd.read_csv(ROOT / "data" / "eval" / f"{split}.csv", keep_default_na=False).set_index("qid")
    sheet = pd.DataFrame({
        "qid": scored.qid, "test_case": scored.test_case, "question": [ev.loc[q].question for q in scored.qid],
        "expected_behaviour": scored.expected_behaviour, "system_behaviour": scored.final_behaviour,
        "reference_answer": scored.reference, "system_answer": scored.final_answer, "citation": scored.citation,
        "auto_score_(proxy_only)": scored.get("auto_score", ""), "scorer_A": "", "scorer_B": "", "settled_score": "", "notes": ""})
    p1 = SCORE_DIR / f"{run}__{split}_correctness_sheet.csv"
    _keep_human(sheet, p1, HUMAN_COLS_CORRECT).to_csv(p1, index=False)
    facts = scored[(scored.final_behaviour == "answer") & (scored.expected_behaviour == "answer")]
    pick = facts.sample(min(n_t7, len(facts)), random_state=seed).sort_values("qid")
    t7 = pd.DataFrame({"qid": pick.qid, "question": [ev.loc[q].question for q in pick.qid], "system_answer": pick.final_answer,
                       "cited_passages": pick.citation, "scorer_A_claim_supported": "", "scorer_B_claim_supported": "", "notes": ""})
    p2 = SCORE_DIR / f"{run}__{split}_T7_evidence_sheet.csv"
    _keep_human(t7, p2, HUMAN_COLS_T7).to_csv(p2, index=False)
    return {"correctness": p1, "t7": p2, "n_t7": len(t7)}


def _filled(df: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    """The rows where both given score columns are non-empty, as integers."""
    d = df[[a, b]].replace("", np.nan).dropna()
    return d.astype(float).astype(int)


def kappa_report(sheet_path, a="scorer_A", b="scorer_B", min_items: int = 10) -> dict | None:
    """Agreement and Cohen's kappa (plain and quadratic) for two scorers; None until `min_items` rows have both scores."""
    df = pd.read_csv(sheet_path, keep_default_na=False)
    d = _filled(df, a, b)
    if len(d) < min_items:
        return None
    return {"n_scored_by_both": int(len(d)), "raw_agreement": float((d[a] == d[b]).mean()),
            "kappa": cohen_kappa(d[a], d[b]), "kappa_quadratic": cohen_kappa(d[a], d[b], weights="quadratic")}


def human_correctness(sheet_path) -> dict | None:
    """
    Total score / (2 x items) and share fully correct, from the `settled_score` column.

    Covers items whose expected behaviour is "answer" (T4 items are excluded). Returns None until every
    such row has a settled score.
    """
    df = pd.read_csv(sheet_path, keep_default_na=False)
    df = df[df.expected_behaviour == "answer"]
    s = pd.to_numeric(df.settled_score.replace("", np.nan), errors="coerce")
    if s.isna().any() or len(s) == 0:
        return None
    return {"n": int(len(s)), "score_pct_of_max": float(s.sum() / (2 * len(s))), "pct_fully_correct": float((s == 2).mean())}


def faithfulness(t7_path) -> dict | None:
    """
    T7: share of sampled answers that BOTH scorers judged supported by the cited passage, plus kappa.

    None until every row is scored by both; kappa is NaN if either scorer gave only one label.
    """
    df = pd.read_csv(t7_path, keep_default_na=False)
    d = _filled(df, "scorer_A_claim_supported", "scorer_B_claim_supported")
    if len(d) < len(df):
        return None
    both = (d.mean(axis=1) == 1.0)
    return {"n": int(len(d)), "supported_by_both_pct": float(both.mean()), "kappa": cohen_kappa(d.iloc[:, 0], d.iloc[:, 1]) if d.nunique().min() > 1 else float("nan")}
