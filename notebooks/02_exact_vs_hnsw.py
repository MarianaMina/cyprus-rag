"""Step 5 experiment: exact vs approximate (HNSW) nearest-neighbour search.

For 200 listings used as queries, compare HNSW's top-10 with the exact top-10.
Run:  uv run python notebooks/02_exact_vs_hnsw.py
"""

import time

import numpy as np
from pgvector.psycopg import register_vector

from cyprus_rag.db import get_conn
from cyprus_rag.embed import create_index

K, N_QUERIES = 10, 200
SQL = "SELECT id FROM listings ORDER BY embedding <=> %s LIMIT %s"  # <=> is cosine distance


def run(conn, queries):
    results, t0 = [], time.perf_counter()
    for q in queries:
        results.append([r[0] for r in conn.execute(SQL, (q, K)).fetchall()])
    return results, (time.perf_counter() - t0) / len(queries) * 1000


with get_conn() as conn:
    register_vector(conn)
    rows = conn.execute("SELECT embedding FROM listings ORDER BY id").fetchall()
    rng = np.random.default_rng(0)
    queries = [rows[i][0] for i in rng.choice(len(rows), N_QUERIES, replace=False)]

    create_index(conn, "none")
    exact, exact_ms = run(conn, queries)
    print("exact (no index):", conn.execute("EXPLAIN " + SQL, (queries[0], K)).fetchall()[1][0].strip())

    create_index(conn, "hnsw")
    for ef in (10, 40, 100):
        conn.execute(f"SET hnsw.ef_search = {ef}")
        approx, ms = run(conn, queries)
        recall = np.mean([len(set(a) & set(e)) / K for a, e in zip(approx, exact)])
        print(f"hnsw ef_search={ef:<3}  recall@{K} vs exact = {recall:.3f}   {ms:.2f} ms/query")
    print(f"exact                      recall@{K} = 1.000   {exact_ms:.2f} ms/query")
    print("hnsw plan:", conn.execute("EXPLAIN " + SQL, (queries[0], K)).fetchall()[1][0].strip())
