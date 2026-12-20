"""Keyword search over listings with Postgres full-text search (the old-school baseline).

Matching is on word roots (stems), in English and Greek. A listing matches if it contains
ANY query word; listings with more matching words rank higher.
"""

import re

import psycopg
from psycopg.rows import dict_row

GREEK_WORD = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]+")

# plainto_tsquery("a b") gives 'a' & 'b' (ALL words). We swap & for | (ANY word) and let
# ts_rank put the listings that match the most words first.
# The English stemmer sees the whole query (and drops English stopwords like "in", "with").
# The Greek stemmer sees only the Greek words (%(g)s), so it never keeps English stopwords.
SEARCH_SQL = """
WITH q AS (
    SELECT (replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery ||
            replace(plainto_tsquery('greek',   %(g)s)::text, '&', '|')::tsquery) AS tsq
)
SELECT l.id, l.title, l.district, l.area, l.price, ts_rank(l.tsv, q.tsq) AS score
FROM listings l, q
WHERE l.tsv @@ q.tsq
ORDER BY score DESC, l.id
LIMIT %(k)s
"""


def keyword_search(conn: psycopg.Connection, query: str, k: int = 10) -> list[dict]:
    """Top-k listings for a free-text query, best first. Empty or stopword-only query gives []."""
    if not query.strip():
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SEARCH_SQL, {"q": query, "g": " ".join(GREEK_WORD.findall(query)), "k": k})
        return cur.fetchall()
