import numpy as np
import pytest

from cyprus_rag.db import get_conn
from cyprus_rag.embed import Embedder
from cyprus_rag.vector import vector_search


@pytest.fixture(scope="module")
def conn():
    with get_conn() as c:
        yield c


class SpyEmbedder(Embedder):
    """Records how it was called, returns a fixed unit vector."""

    def __init__(self):
        super().__init__("spy")
        self.prefixes = []

    def encode(self, texts, prefix, batch_size=32):
        self.prefixes.append(prefix)
        v = np.ones(384, dtype=np.float32)
        return np.array([v / np.linalg.norm(v)] * len(texts))


def test_query_is_embedded_with_query_prefix(conn):
    spy = SpyEmbedder()
    vector_search(conn, "anything", k=3, embedder=spy)
    assert spy.prefixes == ["query: "]


def test_empty_query_returns_nothing(conn):
    spy = SpyEmbedder()
    assert vector_search(conn, "  ", embedder=spy) == [] and spy.prefixes == []


def test_k_respected_and_sorted_best_first(conn):
    hits = vector_search(conn, "quiet villa with a pool near the sea", k=8)
    assert len(hits) == 8
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert all(-1.0 <= s <= 1.0 for s in scores)


def test_a_listings_own_description_finds_that_listing(conn):
    row = conn.execute("SELECT id, description FROM listings WHERE id = 'listing_5'").fetchone()
    top = [h["id"] for h in vector_search(conn, row[1], k=5)]
    assert row[0] in top


def test_synonym_without_shared_words_still_finds_beach_listings(conn):
    # keyword search returns 0 hits for "seaside": the data says "beach". Vector search must not.
    hits = vector_search(conn, "seaside", k=20)
    assert len(hits) == 20
    near_beach = conn.execute(
        "SELECT count(*) FROM listings WHERE id = ANY(%s) AND ('near_beach' = ANY(features) OR 'sea_view' = ANY(features))",
        ([h["id"] for h in hits],)).fetchone()[0]
    assert near_beach >= 16  # chance is 43% of listings (about 9 of 20)
