"""Vector search: find listings whose MEANING is closest to the question.

The question is embedded with the SAME model as the listings (a different model would put
the numbers on a different map), but with the "query: " prefix instead of "passage: ".
"""

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from .embed import Embedder
from .filters import Filters

_default_embedder: Embedder | None = None


def default_embedder() -> Embedder:
    """One shared model for the whole process: loading it takes a few seconds."""
    global _default_embedder
    if _default_embedder is None:
        _default_embedder = Embedder()
    return _default_embedder


# <=> is cosine distance (0 = same direction). score = 1 - distance = cosine similarity.
# {where} holds the structured filters. The database applies them BEFORE picking the top k
# (pre-filtering). Filtering after the top k would throw away good matches: the nearest 10
# listings might all fail the filter, leaving nothing even if hundreds of listings fit.
SEARCH_SQL = """
SELECT id, title, district, area, price, 1 - (embedding <=> %(v)s) AS score
FROM listings
{where}
ORDER BY embedding <=> %(v)s
LIMIT %(k)s
"""


def vector_search(conn: psycopg.Connection, query: str, k: int = 10,
                  filters: Filters | None = None, embedder: Embedder | None = None) -> list[dict]:
    """Top-k listings by meaning that also satisfy the filters, best first.
    Same result shape as keyword_search."""
    if not query.strip():
        return []
    embedder = embedder or default_embedder()
    vec = embedder.encode([query], prefix="query: ")[0]
    register_vector(conn)
    where, params = (filters or Filters()).to_sql()
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SEARCH_SQL.format(where=where), {"v": vec, "k": k, **params})
        return cur.fetchall()
