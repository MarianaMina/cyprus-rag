"""Turn every listing into a vector and store it in pgvector.

Run:  uv run python -m cyprus_rag.embed [--mode description|description_plus_facts]
Safe to re-run: embeddings are cached on disk (data/cache/), so unchanged text is never
embedded twice, and the database update just overwrites the same values.
"""

import argparse
import hashlib
import time
from pathlib import Path

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from .db import EMBED_DIM, get_conn, init_schema
from .schema import Listing

MODEL_NAME = "intfloat/multilingual-e5-small"
CACHE_PATH = Path("data/cache/embeddings.npz")
MODES = ("description", "description_plus_facts")


def embedding_text(l: Listing, mode: str = "description") -> str:
    """What we embed. 'description' is the baseline; the other adds structured facts (Step 16 ablation)."""
    if mode == "description":
        return l.description
    if mode == "description_plus_facts":
        facts = (f"{l.type.value} in {l.area}, {l.district.value}. {l.bedrooms} bedrooms, "
                 f"{l.bathrooms} bathrooms, {l.size_m2} m2. Features: {', '.join(f.value for f in l.features)}.")
        return f"{facts} {l.description}"
    raise ValueError(f"unknown mode {mode!r}")


def cache_key(model: str, prefix: str, text: str) -> str:
    return hashlib.sha256(f"{model}|{prefix}|{text}".encode()).hexdigest()


class Embedder:
    """Wraps the model. Loaded lazily, so a fully cached run never touches the model."""

    def __init__(self, model_name: str = MODEL_NAME):
        self.model_name = model_name
        self._model = None

    def encode(self, texts: list[str], prefix: str, batch_size: int = 32) -> np.ndarray:
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        # E5 models need "passage: " for documents and "query: " for questions.
        return self._model.encode([prefix + t for t in texts], batch_size=batch_size,
                                  normalize_embeddings=True, show_progress_bar=False)


def load_cache(path: Path) -> dict[str, np.ndarray]:
    if not path.exists():
        return {}
    data = np.load(path, allow_pickle=False)
    return dict(zip(data["keys"].tolist(), data["vecs"]))


def save_cache(path: Path, cache: dict[str, np.ndarray]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, keys=np.array(list(cache)), vecs=np.stack(list(cache.values())))


def embed_cached(texts: list[str], embedder: Embedder, prefix: str = "passage: ",
                 cache_path: Path = CACHE_PATH) -> tuple[np.ndarray, int]:
    """Return (vectors in input order, number freshly computed). Only cache misses are embedded."""
    cache = load_cache(cache_path)
    keys = [cache_key(embedder.model_name, prefix, t) for t in texts]
    todo = sorted({i for i, k in enumerate(keys) if k not in cache}, key=lambda i: keys[i])
    todo = list({keys[i]: i for i in todo}.values())  # de-duplicate identical texts
    if todo:
        new = embedder.encode([texts[i] for i in todo], prefix)
        for i, v in zip(todo, new):
            cache[keys[i]] = v
        save_cache(cache_path, cache)
    return np.stack([cache[k] for k in keys]), len(todo)


def embed_all(conn: psycopg.Connection, embedder: Embedder, mode: str = "description",
              cache_path: Path = CACHE_PATH) -> dict:
    init_schema(conn)
    register_vector(conn)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, title, description, description_language, type, district, area, price, "
                    "bedrooms, bathrooms, size_m2, features, listing_date FROM listings ORDER BY id")
        listings = [Listing(**r) for r in cur.fetchall()]
    start = time.perf_counter()
    vecs, fresh = embed_cached([embedding_text(l, mode) for l in listings], embedder, cache_path=cache_path)
    elapsed = time.perf_counter() - start
    assert vecs.shape[1] == EMBED_DIM
    with conn.cursor() as cur:
        cur.executemany("UPDATE listings SET embedding = %s WHERE id = %s",
                        [(v, l.id) for v, l in zip(vecs, listings)])
    conn.commit()
    return {"listings": len(listings), "embedded_now": fresh, "from_cache": len(listings) - fresh,
            "seconds": round(elapsed, 1), "cost_usd": 0.0}  # local model: no API cost


def create_index(conn: psycopg.Connection, kind: str) -> None:
    """kind: 'hnsw' (approximate, fast) or 'none' (exact scan)."""
    conn.execute("DROP INDEX IF EXISTS listings_embedding_hnsw")
    if kind == "hnsw":
        conn.execute("CREATE INDEX listings_embedding_hnsw ON listings "
                     "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)")
    conn.commit()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=MODES, default="description")
    args = ap.parse_args()
    with get_conn() as conn:
        stats = embed_all(conn, Embedder(), args.mode)
        create_index(conn, "hnsw")
    print(stats)


if __name__ == "__main__":
    main()
