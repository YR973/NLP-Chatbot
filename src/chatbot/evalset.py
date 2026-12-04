"""Build, validate and freeze the evaluation set (owner: evaluation harness).

Usage:
  python -m src.chatbot.evalset build      # write data/eval/dev.csv and test.csv from eval_source.py
  python -m src.chatbot.evalset validate   # structure + automatic evidence check against the corpus pages
  python -m src.chatbot.evalset freeze     # write data/eval/test_frozen.json (date + sha256 of test.csv)
  python -m src.chatbot.evalset verify     # check test.csv still matches the frozen hash
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from .data import build_pages

EVAL_DIR = Path(__file__).resolve().parents[2] / "data" / "eval"
COLUMNS = ["qid", "test_case", "split", "question", "reference_answer", "expected_behaviour", "gold_pages", "alt_gold_pages",
           "evidence", "key_facts", "source_location", "paraphrase_of", "context", "clarify_keywords", "clarification_reply",
           "written_by", "checked_by", "ai_drafted"]


def norm_ws(s: str) -> str:
    """Normalise quotes, dashes, spacing and case so that evidence phrases match extracted PDF text."""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def load_source():
    """Import data/eval/eval_source.py by path and return its list of items."""
    spec = importlib.util.spec_from_file_location("eval_source", EVAL_DIR / "eval_source.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.ITEMS


def suggest_alt_gold(row, pages) -> str:
    """
    AUTO-SUGGESTED alternative gold pages in S2/S3, which repeat some facts of S1.

    A page qualifies if it contains ALL key facts of the item and at least 60% of the content stems of
    the question (plus the T4 reply). At most the best 2 pages are returned. This is a deterministic
    rule, not hand labelling: the group should spot-check it (README, "Human checks still owed").
    """
    from .retrieve import tokenize
    from .metrics import key_fact_coverage
    if row.expected_behaviour == "decline" or not row.key_facts:
        return ""
    q = set(tokenize(row.question + " " + row.clarification_reply))
    if not q:
        return ""
    cands = []
    for p in pages:
        if p.source_id == "S1" or p.kind != "content":
            continue
        ov = len(q & set(tokenize(p.text))) / len(q)
        if ov >= 0.6 and key_fact_coverage(p.text, row.key_facts) == 1.0:
            cands.append((ov, f"{p.source_id}:{p.page}"))
    return ",".join(c for _, c in sorted(cands, reverse=True)[:2])


def build() -> pd.DataFrame:
    """
    Regenerate all_items.csv, dev.csv and test.csv from eval_source.py and return all items.

    This overwrites the frozen test.csv; if its content changes, `verify` fails.
    """
    df = pd.DataFrame(load_source())
    pages = build_pages()
    df["alt_gold_pages"] = [suggest_alt_gold(r, pages) for r in df.itertuples()]
    df = df[COLUMNS].fillna("")
    df.to_csv(EVAL_DIR / "all_items.csv", index=False)
    for split in ("dev", "test"):
        df[df.split == split].to_csv(EVAL_DIR / f"{split}.csv", index=False)
    return df


def page_text_index() -> dict[tuple[str, int], str]:
    """Map (source id, printed page) to normalised page text."""
    return {(p.source_id, p.page): norm_ws(p.text) for p in build_pages()}


def validate(df: pd.DataFrame | None = None) -> list[str]:
    """
    Check counts per test case, split rules, required fields, and that every evidence phrase occurs on a
    gold page; also warn if an out-of-scope keyword appears in the corpus. Returns problems (empty = OK).

    Called without a DataFrame (as the command line does) it first runs build(), which rewrites the CSVs.
    """
    df = build() if df is None else df
    probs = []
    idx = page_text_index()
    counts = df.test_case.value_counts().to_dict()
    expect = {"T1": 40, "T2": 20, "T3": 15, "T4": 10, "T5": 10, "T6": 5}
    if counts != expect:
        probs.append(f"test-case counts {counts} != {expect}")
    if df.qid.duplicated().any():
        probs.append("duplicate qid")
    test = df[df.split == "test"]
    if len(test) < 50:
        probs.append(f"test split has only {len(test)} items")
    for tc in expect:
        if (test.test_case == tc).sum() == 0:
            probs.append(f"test split lacks {tc}")
    if (test.test_case == "T4").sum() < 5: probs.append("test has <5 T4")
    if (test.test_case == "T5").sum() < 5: probs.append("test has <5 T5")
    for _, r in df.iterrows():
        if r.paraphrase_of:
            o = df[df.qid == r.paraphrase_of]
            if o.empty or o.iloc[0].split != r.split:
                probs.append(f"{r.qid}: paraphrase not in same split as {r.paraphrase_of}")
        if r.test_case == "T6" and not r.context:
            probs.append(f"{r.qid}: T6 without context")
        if r.test_case == "T4" and not (r.clarification_reply and r.clarify_keywords):
            probs.append(f"{r.qid}: T4 without clarification reply/keywords")
        if r.expected_behaviour == "answer" and not r.gold_pages:
            probs.append(f"{r.qid}: answerable but no gold pages")
        if r.gold_pages:
            pages = []
            for g in r.gold_pages.split(","):
                sid, pg = g.split(":")
                if (sid, int(pg)) not in idx:
                    probs.append(f"{r.qid}: gold page {g} not in corpus")
                else:
                    pages.append(idx[(sid, int(pg))])
            blob = " ".join(pages)
            for ev in [e for e in r.evidence.split(" || ") if e]:
                if norm_ws(ev) not in blob:
                    probs.append(f"{r.qid}: evidence not found on gold pages: {ev!r}")
    # T5 questions must not be answerable from the corpus (crude keyword check)
    corpus = " ".join(idx.values())
    for kw in ("futsal", "salary", "betting", "bet on", "hamstring", "rugby", "formations", "4-4-2", "omani", "points for a win", "league table"):
        if re.search(rf"\b{re.escape(kw)}\b", corpus):
            probs.append(f"corpus contains out-of-scope keyword {kw!r} (check T5 items)")
    return probs


def freeze() -> dict:
    """
    Record today's date and the SHA-256 of test.csv, keeping earlier freezes under "history".

    Do not run this to silence a failed `verify`: it redefines which test set is "frozen".
    """
    test_path = EVAL_DIR / "test.csv"
    h = hashlib.sha256(test_path.read_bytes()).hexdigest()
    prev = json.loads((EVAL_DIR / "test_frozen.json").read_text()) if (EVAL_DIR / "test_frozen.json").exists() else {}
    hist = prev.get("history", []) + ([{"frozen_on": prev["frozen_on"], "sha256": prev["sha256"]}] if prev else [])
    info = {"file": "data/eval/test.csv", "n_items": int(len(pd.read_csv(test_path))), "sha256": h, "frozen_on": date.today().isoformat(), "history": hist,
            "rule": "Test questions/answers are never used in prompts, thresholds, index or tuning; all tuning uses dev.csv only."}
    (EVAL_DIR / "test_frozen.json").write_text(json.dumps(info, indent=2))
    return info


def verify_frozen() -> bool:
    """True if test.csv still has the recorded SHA-256."""
    info = json.loads((EVAL_DIR / "test_frozen.json").read_text())
    return hashlib.sha256((EVAL_DIR / "test.csv").read_bytes()).hexdigest() == info["sha256"]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "validate"
    if cmd == "build":
        print(build().groupby(["split", "test_case"]).size().unstack(0))
    elif cmd == "validate":
        p = validate()
        print("OK" if not p else "\n".join(p))
    elif cmd == "freeze":
        print(freeze())
    elif cmd == "verify":
        print("frozen test set intact:", verify_frozen())
