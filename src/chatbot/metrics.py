"""Metrics of Section 2.3, all computed locally (owner: evaluation harness).
EM / token-F1 follow SQuAD normalisation (Rajpurkar et al., 2016); ROUGE-L via `rouge-score`; BERTScore via `bert-score` with a local
distilbert-base-uncased (6 layers); Recall@k / MRR use page-level gold labels; Cohen's kappa via scikit-learn.
"""
from __future__ import annotations

import collections
import re
import string

import numpy as np

from .config import ROOT


def normalize_answer(s: str) -> str:
    """SQuAD normalisation: lower-case, strip ASCII punctuation, drop the articles a/an/the, squeeze spaces."""
    s = s.lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def exact_match(pred: str, ref: str) -> float:
    """1.0 if prediction and reference are identical after normalisation, else 0.0."""
    return float(normalize_answer(pred) == normalize_answer(ref))


def token_f1(pred: str, ref: str) -> float:
    """Harmonic mean of precision and recall over the shared normalised tokens (with multiplicity)."""
    p, r = normalize_answer(pred).split(), normalize_answer(ref).split()
    common = collections.Counter(p) & collections.Counter(r)
    n = sum(common.values())
    if not p or not r or n == 0:
        return 0.0
    prec, rec = n / len(p), n / len(r)
    return 2 * prec * rec / (prec + rec)


# ROUGE scorer, created on first use.
_rouge = None


def rouge_l(pred: str, ref: str) -> float:
    """ROUGE-L F1 (longest common subsequence of stemmed words) between reference and prediction."""
    global _rouge
    if _rouge is None:
        from rouge_score import rouge_scorer
        _rouge = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
    return _rouge.score(ref, pred)["rougeL"].fmeasure


def bertscore_f1(preds: list[str], refs: list[str], model_dir: str = "models/distilbert-base-uncased") -> list[float]:
    """BERTScore F1 per pair using the local DistilBERT, without baseline rescaling. Loads the model on every call."""
    if not preds:
        return []
    from bert_score import BERTScorer
    sc = BERTScorer(model_type=str(ROOT / model_dir), num_layers=6, batch_size=16, device="cpu", lang="en")
    _, _, f = sc.score(preds, refs)
    return [float(x) for x in f]


def _fact_present(fact_alts: str, text: str) -> bool:
    """
    True if any '|'-separated alternative occurs in the text (case-insensitive).

    An alternative containing one of ?+*[]()\\ is treated as a regular expression. Matching is by
    substring, NOT whole word: "no" also matches "not" and "5" matches "15", so short alternatives
    over-credit answers.
    """
    t = re.sub(r"\s+", " ", text.lower().replace("’", "'"))
    for alt in fact_alts.split("|"):
        alt = alt.strip().lower()
        if not alt:
            continue
        if re.search(alt if any(c in alt for c in "?+*[]()\\") else re.escape(alt), t):
            return True
    return False


def key_fact_coverage(answer: str, key_facts: str) -> float:
    """Share of the reference's key facts present in the answer (automatic proxy, not human correctness)."""
    facts = [f for f in key_facts.split(";") if f.strip()]
    if not facts:
        return float("nan")
    return float(np.mean([_fact_present(f, answer) for f in facts]))


def gold_set(gold_pages: str, alt: str = "") -> set[str]:
    """Combine the comma-separated gold and alternative page labels ("S1:109,S2:63") into a set."""
    return {g.strip() for g in (gold_pages + "," + (alt or "")).split(",") if g.strip()}


def retrieval_hits(retrieved: list[dict], gold: set[str], ks=(1, 3, 5)) -> dict:
    """A retrieved chunk is a hit if any page it covers is a gold page. Returns recall@k flags and reciprocal rank."""
    first = None
    for rank, r in enumerate(retrieved, start=1):
        if gold & set(r["pages"]):
            first = rank
            break
    out = {f"recall@{k}": float(first is not None and first <= k) for k in ks}
    out["rr"] = 1.0 / first if first else 0.0
    return out


def percentile(xs, q):
    """numpy percentile (linear interpolation); NaN for an empty input."""
    return float(np.percentile(xs, q)) if len(xs) else float("nan")


def cohen_kappa(a, b, weights=None) -> float:
    """Cohen's kappa between two raters' labels; weights="quadratic" penalises larger disagreements more."""
    from sklearn.metrics import cohen_kappa_score
    return float(cohen_kappa_score(a, b, weights=weights))
