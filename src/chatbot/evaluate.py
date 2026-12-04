"""Evaluation harness: run a configured chatbot over dev/test, save raw outputs, compute metrics (owner: evaluation harness)."""
from __future__ import annotations

import json
import resource
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .config import ROOT
from .metrics import (bertscore_f1, exact_match, gold_set, key_fact_coverage, percentile, retrieval_hits, rouge_l, token_f1)
from .pipeline import Chatbot, Session

EVAL_DIR = ROOT / "data" / "eval"
RUN_DIR = ROOT / "outputs" / "runs"


def load_split(split: str) -> pd.DataFrame:
    """Read data/eval/<split>.csv ("dev" or "test"), keeping empty cells as empty strings."""
    return pd.read_csv(EVAL_DIR / f"{split}.csv", keep_default_na=False)


def run_items(bot: Chatbot, df: pd.DataFrame, run_name: str, split: str) -> list[dict]:
    """Ask every question the way the test case demands (T4: clarify then reply; T6: previous turn first)."""
    recs = []
    extra = lambda qid: {"run": run_name, "split": split, "qid": qid}
    for _, r in df.iterrows():
        sess = Session()
        turns = []
        if r.test_case == "T6":
            turns.append(bot.ask(r.context, sess, extra(r.qid + "-ctx")))
        first = bot.ask(r.question, sess, extra(r.qid))
        turns.append(first)
        final = first
        if r.test_case == "T4" and first["behaviour"] == "clarify":
            final = bot.ask(r.clarification_reply, sess, extra(r.qid + "-reply"))
            turns.append(final)
        recs.append({"qid": r.qid, "test_case": r.test_case, "expected_behaviour": r.expected_behaviour, "first_behaviour": first["behaviour"],
                     "first_answer": first["answer"], "final_behaviour": final["behaviour"], "final_answer": final["answer"],
                     "final_body": final["answer_body"], "citation": final["citation"], "query_used": final["query_used"],
                     "retrieved": final["retrieved"], "used_chunk_ids": final["used_chunk_ids"], "confidence": final["confidence"],
                     "seconds": final["seconds"], "seconds_all_turns": sum(t["seconds"] for t in turns), "reason": final["reason"]})
    return recs


def score_run(recs: list[dict], df: pd.DataFrame, bertscore_model: str = "models/distilbert-base-uncased", do_bert: bool = True) -> pd.DataFrame:
    """
    Turn raw run records into one scored row per question.

    Answerable items (expected "answer" or "clarify" with gold pages) get EM, F1, ROUGE-L, key-fact
    coverage, Recall@k, reciprocal rank, citation_hit and auto_score. T4 items also get clarify_ok (a
    clarifying question containing one of the expected keywords). do_bert=False skips BERTScore.
    """
    rows = []
    d = df.set_index("qid")
    for rec in recs:
        r = d.loc[rec["qid"]]
        row = dict(rec)
        row.pop("retrieved"); row.pop("first_answer")
        gold = gold_set(r.gold_pages, r.alt_gold_pages)
        row["gold_pages"] = r.gold_pages
        row["behaviour_ok"] = float(rec["first_behaviour"] == r.expected_behaviour)
        row["answerable"] = r.expected_behaviour in ("answer", "clarify") and bool(r.gold_pages)
        row["reference"] = r.reference_answer
        if row["answerable"]:
            # a refusal or clarifying question counts as an empty answer
            body = rec["final_body"] if rec["final_behaviour"] == "answer" else ""
            row["em"] = exact_match(body, r.reference_answer)
            row["f1"] = token_f1(body, r.reference_answer)
            row["rougeL"] = rouge_l(body, r.reference_answer) if body else 0.0
            row["key_fact_cov"] = key_fact_coverage(body, r.key_facts) if body else 0.0
            row.update(retrieval_hits(rec["retrieved"], gold))
            used_pages = {p for x in rec["retrieved"] if x["chunk_id"] in rec["used_chunk_ids"] for p in x["pages"]}
            row["citation_hit"] = float(bool(used_pages & gold)) if rec["final_behaviour"] == "answer" else 0.0
            # automatic proxy for the 0/1/2 human score: 2 = all key facts AND a gold page cited; 1 = answered with either; 0 = neither
            cov, cit = row["key_fact_cov"], row["citation_hit"]
            row["auto_score"] = 2 if (cov == 1 and cit == 1) else (1 if (cov > 0 or cit == 1) and rec["final_behaviour"] == "answer" else 0)
        if r.test_case == "T4":
            kws = [k.strip().lower() for k in r.clarify_keywords.split(";") if k.strip()]
            row["clarify_ok"] = float(rec["first_behaviour"] == "clarify" and any(k in rec["first_answer"].lower() for k in kws))
        rows.append(row)
    out = pd.DataFrame(rows)
    if do_bert:
        m = out["answerable"] & (out["final_behaviour"] == "answer")
        scores = bertscore_f1(out.loc[m, "final_body"].tolist(), out.loc[m, "reference"].tolist(), bertscore_model)
        out["bertscore"] = np.nan
        out.loc[m, "bertscore"] = scores
        out.loc[out["answerable"] & ~m, "bertscore"] = 0.0
    return out


def aggregate(scored: pd.DataFrame) -> dict:
    """
    Summarise a scored run into the metrics logged per experiment.

    Rates are means over the relevant items: answerable (retrieval and answer quality), expected
    "decline" (declined_ok), T4 (clarified_ok), expected "answer" (wrongly_refused, first turn).
    Latency uses the final turn only. peak_rss_mb assumes macOS, where ru_maxrss is in bytes
    (Linux reports kilobytes).
    """
    a = scored[scored.answerable]
    ans = scored[scored.expected_behaviour == "answer"]
    dec = scored[scored.expected_behaviour == "decline"]
    cla = scored[scored.expected_behaviour == "clarify"]
    m = {
        "n_items": int(len(scored)), "n_answerable": int(len(a)),
        "recall@1": a["recall@1"].mean(), "recall@3": a["recall@3"].mean(), "recall@5": a["recall@5"].mean(), "mrr": a["rr"].mean(),
        "citation_hit": a["citation_hit"].mean(), "key_fact_cov": a["key_fact_cov"].mean(),
        "auto_score_pct": a["auto_score"].sum() / (2 * len(a)) if len(a) else np.nan, "auto_fully_correct": (a["auto_score"] == 2).mean(),
        "em": a["em"].mean(), "f1": a["f1"].mean(), "rougeL": a["rougeL"].mean(),
        "bertscore": a["bertscore"].mean() if "bertscore" in a else np.nan,
        "declined_ok": (dec["final_behaviour"] == "decline").mean() if len(dec) else np.nan,
        "clarified_ok": scored.loc[scored.test_case == "T4", "clarify_ok"].mean() if (scored.test_case == "T4").any() else np.nan,
        "wrongly_refused": (ans["first_behaviour"] != "answer").mean() if len(ans) else np.nan,
        "behaviour_acc": scored["behaviour_ok"].mean(),
        "latency_median_s": percentile(scored["seconds"], 50), "latency_p95_s": percentile(scored["seconds"], 95),
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6,   # macOS reports bytes
    }
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in m.items()}


def by_test_case(scored: pd.DataFrame) -> pd.DataFrame:
    """Mean of the main per-item metrics for each test case T1-T6."""
    cols = ["recall@1", "recall@5", "rr", "citation_hit", "key_fact_cov", "auto_score", "f1", "behaviour_ok"]
    return scored.groupby("test_case")[[c for c in cols if c in scored]].mean().round(3)


def save_run(name: str, split: str, recs: list[dict], scored: pd.DataFrame) -> Path:
    """Write raw records (JSON lines) and the scored table (CSV) to outputs/runs/<name>__<split>*, overwriting."""
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    p = RUN_DIR / f"{name}__{split}.jsonl"
    p.write_text("\n".join(json.dumps(x, ensure_ascii=False, default=float) for x in recs))
    scored.to_csv(RUN_DIR / f"{name}__{split}_scored.csv", index=False)
    return p


def log_experiment(name: str, split: str, cfg_diff: dict, metrics: dict, note: str = "", path: Path | None = None) -> None:
    """Append one row (time, name, split, config differences, note, metrics) to the experiment log CSV."""
    path = path or ROOT / "outputs" / "experiment_log.csv"
    row = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "name": name, "split": split, "config_changes": json.dumps(cfg_diff, default=str), "note": note, **metrics}
    df = pd.DataFrame([row])
    if path.exists():
        df = pd.concat([pd.read_csv(path), df], ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
