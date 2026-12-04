"""Retrievers (owner: retrieval): TF-IDF (baseline), BM25, dense (MiniLM), hybrid (RRF) and an optional cross-encoder reranker.

Reused / adapted (see ATTRIBUTION.md): TfidfVectorizer settings come from the M1 template; BM25 uses `rank_bm25`;
dense retrieval and reranking follow the sbert.net "Retrieve & Re-Rank" pattern. Generated with Claude Code.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np
from nltk.stem import PorterStemmer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .data import Chunk
from .config import ROOT

# Tokenisation shared by BM25 and the alternative-gold suggestion in evalset. Note the stop list drops 'not' and
# 'no', so BM25 cannot see negation.
_stem = PorterStemmer()
_STOP = set("a an the of to in on at is are was were be been it its this that these those and or for with by from as if do does did "
            "can could should would will may must what when where which who whom how why i you we they he she there than then not no".split())


def tokenize(text: str) -> list[str]:
    """Lower-case, split into word/decimal tokens ("9.15" stays whole), drop stop words, Porter-stem the rest."""
    toks = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower())
    return [_stem.stem(t) for t in toks if t not in _STOP]


class TfidfRetriever:
    """Baseline (M1) retriever: cosine similarity between TF-IDF vectors of 1-2 grams."""
    name = "tfidf"

    def __init__(self, chunks: list[Chunk]):
        """Fit the vocabulary and document matrix on every chunk's index_text."""
        self.chunks = chunks
        self.vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        self.X = self.vec.fit_transform([c.index_text for c in chunks])

    def scores(self, query: str) -> np.ndarray:
        """Cosine similarity of the query with every chunk (one score per chunk, higher is better)."""
        return cosine_similarity(self.vec.transform([query]), self.X).ravel()


class BM25Retriever:
    """Lexical retriever using Okapi BM25 over stemmed tokens."""
    name = "bm25"

    def __init__(self, chunks: list[Chunk]):
        """Tokenise every chunk and build the BM25 index."""
        from rank_bm25 import BM25Okapi
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c.index_text) for c in chunks])

    def scores(self, query: str) -> np.ndarray:
        """BM25 score of every chunk for the query (unbounded, higher is better)."""
        return np.asarray(self.bm25.get_scores(tokenize(query)))


class DenseRetriever:
    """Semantic retriever: cosine similarity of MiniLM sentence embeddings, computed on CPU."""
    name = "dense"

    def __init__(self, chunks: list[Chunk], model_dir: str, cache_dir: Path | None = None):
        """Load the local embedding model and encode the chunks, or load their cached embeddings."""
        from sentence_transformers import SentenceTransformer
        self.chunks = chunks
        self.model = SentenceTransformer(str(ROOT / model_dir), device="cpu")
        # Embedding cache: keyed by the model *path* and all indexed texts. Delete outputs/tmp if model weights change.
        key = hashlib.sha1((model_dir + "||".join(c.index_text for c in chunks)).encode()).hexdigest()[:12]
        cache = (cache_dir or ROOT / "outputs" / "tmp") / f"emb_{key}.npy"
        if cache.exists():
            self.E = np.load(cache)
        else:
            self.E = self.model.encode([c.index_text for c in chunks], batch_size=32, show_progress_bar=False, normalize_embeddings=True)
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.save(cache, self.E)

    def encode(self, texts: list[str]) -> np.ndarray:
        """Embed texts as unit-length vectors, so a dot product equals cosine similarity."""
        return self.model.encode(texts, batch_size=32, show_progress_bar=False, normalize_embeddings=True)

    def scores(self, query: str) -> np.ndarray:
        """Cosine similarity of the query with every chunk."""
        return (self.E @ self.encode([query]).T).ravel()


def rrf(score_lists: list[np.ndarray], k: int = 60) -> np.ndarray:
    """
    Reciprocal rank fusion: each list adds 1 / (k + rank) to a document, with rank starting at 1.

    Only ranks are used, so BM25 and cosine scores need no rescaling. A larger k flattens the
    advantage of the very top ranks.
    """
    fused = np.zeros_like(score_lists[0], dtype=float)
    for s in score_lists:
        ranks = np.empty(len(s), dtype=int)
        ranks[np.argsort(-s)] = np.arange(1, len(s) + 1)
        fused += 1.0 / (k + ranks)
    return fused


class Reranker:
    """Cross-encoder that reads the query and a passage together and returns a relevance logit."""

    def __init__(self, model_dir: str):
        """Load the local cross-encoder on CPU."""
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(str(ROOT / model_dir), device="cpu")

    def score(self, query: str, texts: list[str]) -> np.ndarray:
        """One logit per text (can be negative; higher is more relevant). Slower but sharper than first-stage scores."""
        return np.asarray(self.model.predict([(query, t) for t in texts], show_progress_bar=False))


class Retriever:
    """Config-driven facade: returns ranked (chunk_index, score) with the score that decides the ranking."""

    def __init__(self, chunks: list[Chunk], cfg: dict, shared: dict | None = None):
        """
        Build only the indexes that `retrieval.method` needs.

        `shared` is an optional dict used to reuse one loaded reranker across several chatbots.
        """
        self.chunks, self.cfg = chunks, cfg
        r = cfg["retrieval"]
        self.method = r["method"]
        self.tfidf = TfidfRetriever(chunks) if self.method == "tfidf" else None
        self.bm25 = BM25Retriever(chunks) if self.method in ("bm25", "hybrid") else None
        self.dense = DenseRetriever(chunks, cfg["paths"]["embed_model"]) if self.method in ("dense", "hybrid") else None
        self.reranker = None
        if r.get("rerank"):
            self.reranker = (shared or {}).get("reranker") or Reranker(cfg["paths"]["rerank_model"])
            if shared is not None:
                shared["reranker"] = self.reranker

    def search(self, query: str, k: int | None = None) -> list[tuple[int, float]]:
        """
        Return up to k (chunk index, score) pairs, best first.

        The score scale depends on the config: reranker logit when reranking is on, otherwise the raw
        TF-IDF, BM25, cosine or RRF value. Thresholds and margins are only comparable on the logit scale.
        """
        r = self.cfg["retrieval"]
        k = k or r["k"]
        if self.method == "tfidf":
            s = self.tfidf.scores(query)
        elif self.method == "bm25":
            s = self.bm25.scores(query)
        elif self.method == "dense":
            s = self.dense.scores(query)
        else:
            s = rrf([self.bm25.scores(query), self.dense.scores(query)], r.get("rrf_k", 60))
        # With a reranker, first-stage retrieval only has to put the answer among `candidates`; the cross-encoder orders them.
        n = max(k, r.get("candidates", 20)) if self.reranker else k
        top = np.argsort(-s)[:n]
        if self.reranker:
            rs = self.reranker.score(query, [self.chunks[i].index_text for i in top])
            order = np.argsort(-rs)[:k]
            return [(int(top[o]), float(rs[o])) for o in order]
        return [(int(i), float(s[i])) for i in top[:k]]
