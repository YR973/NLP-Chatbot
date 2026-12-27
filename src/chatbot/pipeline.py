"""End-to-end chatbot: question (+history) -> context rewrite -> scope check -> retrieve (+rerank) -> clarify -> confidence -> cited answer -> JSONL log.

Config-driven (config.yaml + override files); every call is logged with retrieved passage IDs, answer and response time (test case T9).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import ROOT, config_hash, load_config
from .data import Chunk, build_chunks, build_pages
from .respond import (clarifying_question, expand_query, extract_answer, is_followup, out_of_scope_reason, rewrite_followup)
from .retrieve import Reranker, Retriever

# Not currently appended to any answer (kept for the M1 behaviour rule 'not an official decision maker').
DISCLAIMER = "(Explains the IFAB Laws of the Game; the referee's on-field decision is final.)"


@dataclass
class Session:
    """State of one conversation. Create one per dialogue and pass it to every `Chatbot.ask` call."""
    history: list = field(default_factory=list)       # list of dicts: {"q":..., "q_resolved":..., "behaviour":..., "answer":...}
    pending_clarification: str | None = None          # original question awaiting the user's reply


def prepare_chunks(cfg: dict) -> list[Chunk]:
    """Build the passages to index from the `chunking` block: strategy, sizes, front matter, minimum length, sources."""
    c = cfg["chunking"]
    pages = build_pages(extraction=c.get("extraction", "lines"))
    # Optional (off unless the config sets it): leave out whole parts of S1, e.g. the "Law changes" pages, which print deleted wording struck
    # through. Text extraction loses the strike line, so superseded rules would be quoted as current. See configs/m3_no_law_changes.yaml.
    skip = set(c.get("exclude_laws", []))
    pages = [p for p in pages if p.law not in skip]
    drop = ("blank", "divider", "contents") if c.get("drop_front_matter", True) else ("blank", "divider")
    chunks = build_chunks(pages, c["strategy"], max_words=c["max_words"], overlap=c["overlap"], heading_context=c.get("heading_context", True), drop_kinds=drop, section_gap=c.get("section_gap", 1))
    mw = c.get("min_words", 0)
    srcs = set(c.get("sources", ["S1", "S2", "S3"]))
    return [x for x in chunks if len(x.text.split()) >= mw and x.source_id in srcs]


class Chatbot:
    """The assistant: holds the indexed passages and models, and answers one question per `ask` call."""

    def __init__(self, cfg: dict | None = None, shared: dict | None = None, log_path: str | Path | None = "default"):
        """
        Load passages, indexes and models according to `cfg` (defaults to config.yaml).

        shared:   dict for reusing a loaded reranker between instances.
        log_path: "default" uses paths.query_log; a path overrides it (relative to the working directory);
                  None disables logging.

        The cross-encoder is also used for the confidence check and sentence scoring, so it is
        loaded even if retrieval.rerank is false, unless declining is off and the mode is "passage".
        """
        self.cfg = cfg or load_config()
        self.shared = shared if shared is not None else {}
        self.chunks = prepare_chunks(self.cfg)
        self.retriever = Retriever(self.chunks, self.cfg, self.shared)
        self._conf = None
        if self.cfg["response"].get("decline", False) or self.cfg["response"]["mode"] == "extractive":
            self._conf = self.shared.get("reranker") or Reranker(self.cfg["paths"]["rerank_model"])
            self.shared["reranker"] = self._conf
        self.log_path = (ROOT / self.cfg["paths"]["query_log"]) if log_path == "default" else (Path(log_path) if log_path else None)
        self.cfg_hash = config_hash(self.cfg)

    # ------------------------------------------------------------------ main entry
    def ask(self, question: str, session: Session | None = None, log_extra: dict | None = None) -> dict:
        """
        Answer one question and log it.

        Steps: (1) merge a pending clarification reply or rewrite a follow-up; (2) match the scope list;
        (3) retrieve, which runs even when step 2 will decline, so that every query logs passage IDs;
        (4) possibly ask a clarifying question; (5) decline if the cross-encoder score of the top passage
        is below response.threshold; (6) otherwise quote the answer with citations.

        Returns a dict with: question, query_used, query_search, behaviour ("answer" | "clarify" |
        "decline"), answer (shown to the user), answer_body (without citation, used for metrics), citation,
        reason, confidence (None unless step 5 ran), retrieved, used_chunk_ids, seconds, config, config_hash.

        Without a `session` the call is stateless. The session is updated in place.
        """
        t0 = time.perf_counter()
        sess = session or Session()
        R = self.cfg["response"]
        q_used, reason, behaviour, answer, used, ranked = question.strip(), "", "answer", "", [], []

        # 1. resolve context: clarification reply or elliptical follow-up
        if sess.pending_clarification:
            q_used = f"{sess.pending_clarification.rstrip('?')}? {question.strip()}"
            sess.pending_clarification = None
        elif R.get("followup") and sess.history and is_followup(question, True):
            prev = next((h["q_resolved"] for h in reversed(sess.history) if h["behaviour"] == "answer"), sess.history[-1]["q_resolved"])
            q_used = rewrite_followup(question.strip(), prev)

        # 2. scope check (before retrieval)
        oos = out_of_scope_reason(q_used) if (R.get("decline") and R.get("scope_lexicon", True)) else None
        q_search = expand_query(q_used) if R.get("query_expansion") else q_used
        ranked = self.retriever.search(q_search)
        top_chunks = [self.chunks[i] for i, _ in ranked]
        confidence = None
        if oos:
            behaviour, reason = "decline", oos
        else:
            # 3. clarification: never for a query rebuilt from context, so the bot asks at most one question in a row
            cl = clarifying_question(q_used, top_chunks, {"case_split": R.get("clarify_case_split", False)}) if R.get("clarify") and q_used == question.strip() else None
            if cl:
                behaviour, reason, answer = "clarify", cl[0], cl[1]
                sess.pending_clarification = question.strip()
            else:
                # 4. confidence check
                if R.get("decline") and self._conf is not None and ranked:
                    confidence = float(self._conf.score(q_used, [self.chunks[ranked[0][0]].index_text])[0])
                    if confidence < R["threshold"]:
                        behaviour, reason = "decline", f"low retrieval confidence ({confidence:.2f} < {R['threshold']})"
        # 5. compose the reply for the chosen behaviour
        if behaviour == "answer":
            if R["mode"] == "passage":
                used = [ranked[0][0]]
                answer = self.chunks[used[0]].text
            else:
                answer, used = extract_answer(q_used, ranked, self.chunks, lambda q, ts: self._conf.score(q, ts), R.get("max_sentences", 3), expand=R.get("expand_neighbors", False),
                                              sentence_gap=R.get("sentence_gap"))
            cites = []
            for i in used:
                c = self.chunks[i].citation
                if c not in cites:
                    cites.append(c)
            citation = "; ".join(cites)
            answer_text = f"{answer} [{citation}]"
        elif behaviour == "decline":
            citation = ""
            answer_text = (f"I can't answer that: {reason}. I can answer questions about the IFAB Laws of the Game 2026/27 "
                           "(e.g. offside, fouls and misconduct, restarts, match duration, equipment).")
        else:
            citation = ""
            answer_text = answer
        seconds = time.perf_counter() - t0           # answer latency: excludes writing the log
        out = {"question": question, "query_used": q_used, "query_search": q_search, "behaviour": behaviour, "answer": answer_text, "answer_body": answer if behaviour == "answer" else answer_text,
               "citation": citation, "reason": reason, "confidence": confidence,
               "retrieved": [{"chunk_id": self.chunks[i].chunk_id, "pages": [f"{self.chunks[i].source_id}:{p}" for p in self.chunks[i].pages], "score": s,
                              "citation": self.chunks[i].citation} for i, s in ranked],
               "used_chunk_ids": [self.chunks[i].chunk_id for i in used], "seconds": seconds, "config": self.cfg["name"], "config_hash": self.cfg_hash}
        sess.history.append({"q": question, "q_resolved": q_used, "behaviour": behaviour, "answer": answer_text})
        self._log(out, log_extra)
        return out

    def _log(self, out: dict, extra: dict | None):
        """Append one JSON line per query (test case T9). `extra` adds fields such as run name and question id."""
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "question": out["question"], "query_used": out["query_used"], "behaviour": out["behaviour"],
               "retrieved_ids": [r["chunk_id"] for r in out["retrieved"]], "used_ids": out["used_chunk_ids"], "answer": out["answer"],
               "seconds": round(out["seconds"], 4), "config": out["config"], "config_hash": out["config_hash"], **(extra or {})}
        with self.log_path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
