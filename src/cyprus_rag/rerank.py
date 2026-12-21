"""Reranking: hybrid search grabs candidates quickly, a cross-encoder rereads and reorders them.

The cross-encoder reads the question and one listing TOGETHER, so it is more careful than
comparing two separate vectors, but nothing can be precomputed. That is why it only sees the
few candidates, never all listings. A listing hybrid search missed stays missed.
"""

import psycopg

from .embed import Embedder
from .filters import Filters
from .hybrid import hybrid_search

# Chosen in notebooks/08_rerank_comparison.py: as accurate as BAAI/bge-reranker-v2-m3 on our 18
# queries and about 12x faster on CPU. Known risk: it misranked a Greek sample sentence.
MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


class Reranker:
    """Wraps the cross-encoder. Loaded on first use, so importing this stays fast."""

    def __init__(self, model_name: str = MODEL_NAME):
        self.model_name = model_name
        self._model = None

    def score(self, question: str, texts: list[str]) -> list[float]:
        """One score per text; higher means it answers the question better."""
        if self._model is None:
            from sentence_transformers import CrossEncoder
            self._model = CrossEncoder(self.model_name)
        return [float(s) for s in self._model.predict([(question, t) for t in texts])]


def search_and_rerank(conn: psycopg.Connection, query: str, k: int = 5,
                      filters: Filters | None = None, n_candidates: int = 30,
                      reranker: Reranker | None = None,
                      embedder: Embedder | None = None) -> list[dict]:
    """Top-k listings: hybrid search finds n_candidates, the reranker picks the best k.

    Each result is a hybrid result plus `rerank_score` and `hybrid_rank` (where it was before).
    """
    candidates = hybrid_search(conn, query, k=n_candidates, filters=filters,
                               n_candidates=n_candidates, embedder=embedder)
    if not candidates:
        return []
    with conn.cursor() as cur:
        cur.execute("SELECT id, title || '. ' || description FROM listings WHERE id = ANY(%s)",
                    ([c["id"] for c in candidates],))
        texts = dict(cur.fetchall())
    reranker = reranker or Reranker()
    scores = reranker.score(query, [texts[c["id"]] for c in candidates])
    rows = [{**c, "rerank_score": s, "hybrid_rank": rank}
            for rank, (c, s) in enumerate(zip(candidates, scores), start=1)]
    rows.sort(key=lambda r: (-r["rerank_score"], r["hybrid_rank"]))
    return rows[:k]
