"""Hybrid search: ask keyword search AND vector search, then merge with Reciprocal Rank Fusion.

RRF ignores the raw scores (keyword ~0.08, vector ~0.85: different scales) and uses only
each listing's RANK in each list: score = sum over lists of 1 / (60 + rank).
A listing that both searches rank highly wins; a listing only one search found can still appear.
"""

import psycopg

from .embed import Embedder
from .filters import Filters
from .keyword import keyword_search
from .vector import vector_search

RRF_K = 60  # standard constant from the original RRF paper; softens the gap between ranks


def rrf_merge(ranked_lists: list[list[str]], k_const: int = RRF_K) -> list[tuple[str, float]]:
    """Merge ranked lists of ids. Returns [(id, rrf_score)] best first (ties broken by id)."""
    scores: dict[str, float] = {}
    for ids in ranked_lists:
        for rank, id_ in enumerate(ids, start=1):
            scores[id_] = scores.get(id_, 0.0) + 1.0 / (k_const + rank)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


def hybrid_search(conn: psycopg.Connection, query: str, k: int = 10, filters: Filters | None = None,
                  n_candidates: int = 30, embedder: Embedder | None = None) -> list[dict]:
    """Top-k listings by RRF of the keyword top-n and vector top-n (both pre-filtered).

    Each result has the usual fields plus `score` (the RRF score) and `keyword_rank` /
    `vector_rank` (1-based, or None if that search did not return the listing), so you can
    see why a listing ranked where it did.
    """
    kw = keyword_search(conn, query, k=n_candidates, filters=filters)
    vec = vector_search(conn, query, k=n_candidates, filters=filters, embedder=embedder)
    kw_rank = {h["id"]: i for i, h in enumerate(kw, start=1)}
    vec_rank = {h["id"]: i for i, h in enumerate(vec, start=1)}
    details = {h["id"]: h for h in kw + vec}
    merged = rrf_merge([[h["id"] for h in kw], [h["id"] for h in vec]])
    return [
        {**{c: details[id_][c] for c in ("id", "title", "district", "area", "price")},
         "score": score, "keyword_rank": kw_rank.get(id_), "vector_rank": vec_rank.get(id_)}
        for id_, score in merged[:k]
    ]
