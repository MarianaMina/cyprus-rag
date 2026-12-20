import numpy as np
import pytest
from pgvector.psycopg import register_vector

from cyprus_rag.db import EMBED_DIM, get_conn
from cyprus_rag.embed import Embedder, embed_all, embed_cached, embedding_text
from cyprus_rag.generate import generate


class FakeEmbedder(Embedder):
    """Counts how many texts it is asked to embed; returns deterministic unit vectors."""

    def __init__(self):
        super().__init__("fake-model")
        self.calls = 0

    def encode(self, texts, prefix, batch_size=32):
        self.calls += len(texts)
        out = []
        for t in texts:
            v = np.random.default_rng(abs(hash(prefix + t)) % 2**32).normal(size=8)
            out.append(v / np.linalg.norm(v))
        return np.array(out, dtype=np.float32)


def test_embedding_text_modes():
    listing = generate(1, 1)[0].listing
    assert embedding_text(listing, "description") == listing.description
    rich = embedding_text(listing, "description_plus_facts")
    assert listing.description in rich and listing.district.value in rich and f"{listing.size_m2} m2" in rich
    with pytest.raises(ValueError):
        embedding_text(listing, "nope")


def test_cache_embeds_each_text_once(tmp_path):
    emb, cache = FakeEmbedder(), tmp_path / "c.npz"
    v1, fresh1 = embed_cached(["a", "b", "a"], emb, cache_path=cache)
    assert fresh1 == 2 and emb.calls == 2  # duplicate text embedded once
    v2, fresh2 = embed_cached(["a", "b", "c"], emb, cache_path=cache)
    assert fresh2 == 1 and emb.calls == 3  # only "c" is new
    assert np.allclose(v1[0], v2[0]) and np.allclose(v1[0], v1[2])


def test_cache_key_depends_on_prefix(tmp_path):
    emb, cache = FakeEmbedder(), tmp_path / "c.npz"
    embed_cached(["a"], emb, prefix="passage: ", cache_path=cache)
    _, fresh = embed_cached(["a"], emb, prefix="query: ", cache_path=cache)
    assert fresh == 1


def test_all_listings_embedded_and_nearest_is_self():
    with get_conn() as conn:
        embed_all(conn, Embedder())  # fully cached after the first run
        register_vector(conn)
        assert conn.execute("SELECT count(*) FROM listings WHERE embedding IS NULL").fetchone()[0] == 0
        assert conn.execute("SELECT vector_dims(embedding) FROM listings LIMIT 1").fetchone()[0] == EMBED_DIM
        vec = conn.execute("SELECT embedding FROM listings WHERE id = 'listing_5'").fetchone()[0]
        nearest = conn.execute("SELECT id FROM listings ORDER BY embedding <=> %s LIMIT 1", (vec,)).fetchone()[0]
        assert nearest == "listing_5"
