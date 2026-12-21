"""Step 10, piece 3: no reranker vs small reranker vs big reranker, same 18 queries as Step 8.

All three see the same 30 hybrid candidates, so the only thing that changes is the reranker.
P@5 / P@10 = how many of the top 5 / 10 are correct. Time = scoring 30 candidates.

Run:  uv run python notebooks/08_rerank_comparison.py   (slow on a CPU: several minutes)
"""

import runpy
import statistics
import time
from pathlib import Path

from cyprus_rag.db import get_conn
from cyprus_rag.hybrid import hybrid_search
from cyprus_rag.rerank import Reranker

step8 = runpy.run_path(str(Path(__file__).with_name("05_hybrid_comparison.py")), run_name="queries_only")
QUERIES, BY_ID = step8["QUERIES"], step8["by_id"]

MODELS = {"small": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", "big": "BAAI/bge-reranker-v2-m3"}
NAMES = ["none", *MODELS]


def precision(ids, ok, k):
    return sum(ok(BY_ID[i]) for i in ids[:k]) / k


def main() -> None:
    rerankers = {name: Reranker(model) for name, model in MODELS.items()}
    for r in rerankers.values():
        r.score("warm up", ["warm up"])  # load the model outside the timings

    results = {name: [] for name in NAMES}  # (p5, p10, seconds) per query
    with get_conn() as conn:
        print("P@5 per query" + " " * 43 + "".join(f"{n:>8}" for n in NAMES), flush=True)
        for group, query, ok in QUERIES:
            ids = [h["id"] for h in hybrid_search(conn, query, k=30)]
            with conn.cursor() as cur:
                cur.execute("SELECT id, title || '. ' || description FROM listings WHERE id = ANY(%s)", (ids,))
                texts = dict(cur.fetchall())
            line = f"[{group:<7}] {query:<46}"
            for name in NAMES:
                ranked, seconds = ids, 0.0
                if name != "none":
                    start = time.perf_counter()
                    scores = rerankers[name].score(query, [texts[i] for i in ids])
                    seconds = time.perf_counter() - start
                    ranked = [ids[i] for i in sorted(range(len(ids)), key=lambda i: (-scores[i], i))]
                results[name].append((precision(ranked, ok, 5), precision(ranked, ok, 10), seconds))
                line += f"{results[name][-1][0]:>8.0%}"
            print(line, flush=True)

    print(f"\n{'reranker':<10}{'P@5':>6}{'P@10':>7}{'median s':>10}{'better':>8}{'worse':>7}   (P@5 vs none)")
    for name in NAMES:
        rows = results[name]
        better = sum(a[0] > b[0] for a, b in zip(rows, results["none"]))
        worse = sum(a[0] < b[0] for a, b in zip(rows, results["none"]))
        print(f"{name:<10}{statistics.mean(r[0] for r in rows):>6.0%}{statistics.mean(r[1] for r in rows):>7.0%}"
              f"{statistics.median(r[2] for r in rows):>10.1f}{better:>8}{worse:>7}")


if __name__ == "__main__":
    main()
