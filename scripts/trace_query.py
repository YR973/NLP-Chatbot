"""Trace one query through every stage of the chatbot (for the M3 demo: "a trace of one query through your architecture").

It re-computes each stage with the project's own functions and prints the intermediate results, then runs the real
`Chatbot.ask` and checks that the traced retrieval agrees with it. Nothing is logged to outputs/logs and no file is written.

  .venv/bin/python scripts/trace_query.py --assert-offline -q "Can a goal be scored directly from a goal kick?"
  .venv/bin/python scripts/trace_query.py --assert-offline --prev "Can a goal be scored directly from a goal kick?" -q "What about a throw-in?"
  .venv/bin/python scripts/trace_query.py --assert-offline -q "How far must players stand?"

--prev may be given several times; those turns are answered silently first, so the traced question sees the same history
(and the same pending clarification) it would see in a conversation.
"""
from __future__ import annotations

import argparse
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WIDTH = 100


def show(title: str):
    """Print a stage header."""
    print(f"\n{'=' * WIDTH}\n{title}\n{'-' * WIDTH}")


def ms(seconds: float) -> str:
    """Format a duration in milliseconds ("<1 ms" for very short ones)."""
    return "<1 ms" if seconds < 0.0005 else f"{seconds * 1000:.0f} ms"


def one_line(text: str, n: int = 78) -> str:
    """Collapse whitespace and cut the text to n characters."""
    return textwrap.shorten(" ".join(text.split()), width=n, placeholder=" ...")


def main():
    """Parse arguments, build the chatbot, print the trace of one question and compare it with the real answer."""
    ap = argparse.ArgumentParser(description="Trace one query through the football-rules chatbot")
    ap.add_argument("-q", "--question", required=True)
    ap.add_argument("--prev", action="append", default=[], help="earlier turn(s) of the conversation (repeatable)")
    ap.add_argument("--config", nargs="*", default=[])
    ap.add_argument("--assert-offline", action="store_true")
    a = ap.parse_args()

    from src.chatbot import offline
    if a.assert_offline:
        offline.install()
    import numpy as np
    from src.chatbot.config import load_config
    from src.chatbot.pipeline import Chatbot, Session
    from src.chatbot.respond import (clarifying_question, expand_query, is_followup, out_of_scope_reason, rewrite_followup,
                                     split_sentences)
    from src.chatbot.retrieve import rrf

    cfg = load_config(*a.config)
    bot = Chatbot(cfg, log_path=None)
    R, Rt = cfg["response"], cfg["retrieval"]
    sess = Session()
    for p in a.prev:
        bot.ask(p, sess)
    q = a.question.strip()

    net = "offline guard ON" if a.assert_offline else f"network off: {offline.network_is_off()}"
    print(f"TRACE  config '{cfg['name']}' | {len(bot.chunks)} passages | {net}")
    print(f"Question: {q}")
    for p in a.prev:
        print(f"  (earlier turn: {p})")

    # ---- step 1: context
    show("STEP 1  Context: reply to a clarification, follow-up, or a fresh question")
    if sess.pending_clarification:
        q_used = f"{sess.pending_clarification.rstrip('?')}? {q}"
        print(f"  The previous turn was a clarifying question, so the reply is merged with the original question.")
    elif R.get("followup") and sess.history and is_followup(q, True):
        prev = next((h["q_resolved"] for h in reversed(sess.history) if h["behaviour"] == "answer"), sess.history[-1]["q_resolved"])
        q_used = rewrite_followup(q, prev)
        print(f"  Looks like a follow-up of: {prev!r}")
    else:
        q_used = q
        print("  No history to resolve: the question is used as typed.")
    print(f"  Query used: {q_used}")

    # ---- step 2: scope
    show("STEP 2  Scope check (hand-written out-of-scope patterns)")
    oos = out_of_scope_reason(q_used) if (R.get("decline") and R.get("scope_lexicon", True)) else None
    q_search = expand_query(q_used) if R.get("query_expansion") else q_used
    print(f"  Out of scope: {oos if oos else 'no pattern matched'}")
    if q_search != q_used:
        print(f"  Search query after expansion: {q_search}")
    if oos:
        print("  (Retrieval still runs below, so that every query logs passage IDs; the reply will be a decline.)")

    # ---- step 3: retrieval
    show(f"STEP 3  Retrieval: {Rt['method']}" + (" -> RRF -> cross-encoder rerank" if Rt["method"] == "hybrid" and Rt.get("rerank") else ""))
    ret, chunks = bot.retriever, bot.chunks
    k, n_cand = Rt["k"], max(Rt["k"], Rt.get("candidates", 20))
    traced_ids = None
    if Rt["method"] == "hybrid" and ret.bm25 is not None and ret.dense is not None:
        t0 = time.perf_counter(); sb = ret.bm25.scores(q_search); t_b = time.perf_counter() - t0
        t0 = time.perf_counter(); sd = ret.dense.scores(q_search); t_d = time.perf_counter() - t0
        rank_b = np.empty(len(sb), int); rank_b[np.argsort(-sb)] = np.arange(1, len(sb) + 1)
        rank_d = np.empty(len(sd), int); rank_d[np.argsort(-sd)] = np.arange(1, len(sd) + 1)
        print(f"  a) BM25 (stemmed keywords, {ms(t_b)}) top 5:")
        for r, i in enumerate(np.argsort(-sb)[:5], 1):
            print(f"       {r}. {chunks[i].chunk_id:<14} score {sb[i]:6.2f}   {chunks[i].citation}")
        print(f"  b) Dense (MiniLM embeddings, cosine, {ms(t_d)}) top 5:")
        for r, i in enumerate(np.argsort(-sd)[:5], 1):
            print(f"       {r}. {chunks[i].chunk_id:<14} cosine {sd[i]:.3f}   {chunks[i].citation}")
        fused = rrf([sb, sd], Rt.get("rrf_k", 60))
        order = np.argsort(-fused)
        print(f"  c) Reciprocal rank fusion, 1/({Rt.get('rrf_k', 60)}+rank) from each list; top 5 of {n_cand} candidates:")
        print("       #  passage         BM25 rank  dense rank    RRF")
        for r, i in enumerate(order[:5], 1):
            print(f"       {r}  {chunks[i].chunk_id:<14} {rank_b[i]:>8} {rank_d[i]:>11}   {fused[i]:.4f}")
        cand = order[:n_cand]
        if ret.reranker:
            t0 = time.perf_counter(); rs = ret.reranker.score(q_search, [chunks[i].index_text for i in cand]); t_r = time.perf_counter() - t0
            best = np.argsort(-rs)[:k]
            print(f"  d) Cross-encoder reads the question with each of the {len(cand)} candidates ({ms(t_r)}); best {k} by logit:")
            print("       #  passage         logit   was RRF #   citation")
            for r, o in enumerate(best, 1):
                print(f"       {r}  {chunks[cand[o]].chunk_id:<14} {rs[o]:6.2f}   {o + 1:>7}     {chunks[cand[o]].citation}")
            traced_ids = [int(cand[o]) for o in best]
        else:
            traced_ids = [int(i) for i in cand[:k]]
    else:
        print("  (This configuration is not hybrid; showing only the ranked result.)")
    ranked = ret.search(q_search)
    top_chunks = [chunks[i] for i, _ in ranked]
    if traced_ids is not None:
        print(f"  Check: the traced top {k} equals the pipeline's retrieval: {'yes' if traced_ids == [i for i, _ in ranked] else 'NO'}")
    else:
        for r, (i, s) in enumerate(ranked, 1):
            print(f"       {r}. {chunks[i].chunk_id:<14} score {s:6.2f}   {chunks[i].citation}")

    # ---- step 4: clarify
    show("STEP 4  Does the answer depend on a detail the question lacks? (clarification rules R1-R4)")
    cl = None
    if oos:
        print("  Skipped: already out of scope.")
    elif not R.get("clarify"):
        print("  Clarification is switched off in this configuration.")
    elif q_used != q:
        print("  Skipped: the query was rebuilt from context, so the bot never asks two questions in a row.")
    else:
        cl = clarifying_question(q_used, top_chunks, {"case_split": R.get("clarify_case_split", False)})
        print(f"  Rule fired: {cl[0]}\n  Question asked: {cl[1]}" if cl else "  No rule fired: the question is specific enough.")

    # ---- step 5: confidence
    show("STEP 5  Confidence: cross-encoder score of the best passage against the question")
    conf = None
    if oos or cl:
        print("  Skipped: the reply is already decided.")
    elif R.get("decline") and bot._conf is not None and ranked:
        conf = float(bot._conf.score(q_used, [top_chunks[0].index_text])[0])
        verdict = "below the threshold: DECLINE" if conf < R["threshold"] else "at or above the threshold: go on and answer"
        print(f"  Score {conf:.2f}, threshold {R['threshold']}  ->  {verdict}")
    else:
        print("  Declining by confidence is switched off.")

    # ---- step 6: extraction (computed after the real call, so the sentences it kept can be marked)
    # The real call changes the session, so everything above had to be computed first.
    out = bot.ask(q, sess)

    show("STEP 6  Extractive answer: score every sentence of the best passage, keep the best")
    if out["behaviour"] != "answer":
        print(f"  Not reached: the reply is a {out['behaviour']}.")
    else:
        top_i, top_s = ranked[0]
        pool = [top_i]
        if len(ranked) > 1 and (top_s - ranked[1][1]) <= 3.0 and chunks[ranked[1][0]].source_id == "S1":
            pool.append(ranked[1][0])
            print(f"  Second passage pooled too: its score is within 3.0 of the best ({ranked[1][1]:.2f} vs {top_s:.2f}).")
        cands = [(ci, s) for ci in pool for s in (split_sentences(chunks[ci].text) or [chunks[ci].text])]
        sc = np.asarray(bot._conf.score(q_used, [s for _, s in cands]))
        print(f"  {len(cands)} candidate sentences from {', '.join(chunks[ci].chunk_id for ci in pool)}; '*' = quoted in the answer:")
        for j in np.argsort(-sc)[:8]:
            mark = "*" if cands[j][1] in out["answer_body"] else " "
            print(f"    {mark} {sc[j]:6.2f}  {one_line(cands[j][1])}")

    # ---- final
    show("RESULT  (the real Chatbot.ask)")
    print(f"  Behaviour: {out['behaviour']}   Time: {ms(out['seconds'])}   Citation: {out['citation'] or '-'}")
    print("  Reply:")
    print(textwrap.fill(out["answer"], width=WIDTH - 4, initial_indent="    ", subsequent_indent="    "))
    agree = [r["chunk_id"] for r in out["retrieved"]] == [c.chunk_id for c in top_chunks]
    print(f"\n  Check: retrieved passages of the real call equal the traced ones: {'yes' if agree else 'NO'}")
    if a.assert_offline:
        print(f"  Outside connections attempted: {len(offline.blocked_attempts)}")


if __name__ == "__main__":
    main()
