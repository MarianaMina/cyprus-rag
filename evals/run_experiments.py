"""Experiment runner (Step 16): change ONE thing, score on the dev questions, add a row to a table.

Every experiment uses Claude's saved parses (evals/results/parsed_dev.json), so it costs nothing
as long as the parser prompt has not changed. Embedding experiments re-embed locally (free) and
always put the baseline embeddings back afterwards.

Run:  uv run python evals/run_experiments.py embedding_text
The held-out questions are for the very end.
"""

import argparse
import sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).parent))  # reuse the helpers of run_retrieval.py
from run_retrieval import RESULTS, SPLIT, load_questions, parse_all, score  # noqa: E402

from cyprus_rag.db import get_conn
from cyprus_rag.embed import Embedder, create_index, embed_all
from cyprus_rag.hybrid import hybrid_search
from cyprus_rag.rerank import Reranker, search_and_rerank

BASELINE_MODE = "description"
MEASURES = ["P@5", "capped recall@10", "MRR"]


def evaluate(conn, questions, parsed, searches: dict) -> dict[str, dict[str, float]]:
    """name of search -> average of each measure over the questions that have an answer."""
    rows = {name: [] for name in searches}
    for x in questions:
        relevant = set(x["relevant_ids"])
        query = parsed[x["id"]]
        for name, search in searches.items():
            found = [h["id"] for h in search(conn, query.semantic_query, query.filters)]
            rows[name].append(score(found, relevant))
    return {name: {m: mean(r[m] for r in results) for m in MEASURES} for name, results in rows.items()}


def table(results: dict[str, dict[str, dict[str, float]]]) -> str:
    """results: variant -> search name -> measures. One row per variant and search."""
    lines = ["| variant | search | " + " | ".join(MEASURES) + " |", "|" + " --- |" * (2 + len(MEASURES))]
    for variant, by_search in results.items():
        for name, values in by_search.items():
            lines.append(f"| {variant} | {name} | " + " | ".join(f"{values[m]:.3f}" for m in MEASURES) + " |")
    return "\n".join(lines)


def embedding_text(conn, questions, parsed) -> dict:
    """One change: what text we turn into a vector. The model, filters, queries stay the same."""
    reranker = Reranker()
    searches = {
        "hybrid": lambda c, q, f: hybrid_search(c, q, k=10, filters=f),
        "hybrid+rerank": lambda c, q, f: search_and_rerank(c, q, k=10, filters=f, reranker=reranker),
    }
    results, embedder = {}, Embedder()
    try:
        for mode in ("description", "description_plus_facts"):
            stats = embed_all(conn, embedder, mode)
            create_index(conn, "hnsw")
            print(f"{mode}: {stats}")
            results[mode] = evaluate(conn, questions, parsed, searches)
    finally:
        embed_all(conn, embedder, BASELINE_MODE)  # leave the database as we found it
        create_index(conn, "hnsw")
    return results


def filters(conn, questions, parsed) -> dict:
    """One change: Claude's filters and search text, or the raw question with no filters."""
    from cyprus_rag.filters import Filters
    from cyprus_rag.query_parser import ParsedQuery

    reranker = Reranker()
    searches = {
        "hybrid": lambda c, q, f: hybrid_search(c, q, k=10, filters=f),
        "hybrid+rerank": lambda c, q, f: search_and_rerank(c, q, k=10, filters=f, reranker=reranker),
    }
    raw = {x["id"]: ParsedQuery(filters=Filters(), semantic_query=x["question"]) for x in questions}
    return {"no filters (raw question)": evaluate(conn, questions, raw, searches),
            "Claude's filters": evaluate(conn, questions, parsed, searches)}


EXPERIMENTS = {"embedding_text": embedding_text, "filters": filters}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", choices=EXPERIMENTS)
    name = ap.parse_args().experiment
    everything = load_questions()
    parsed = parse_all(everything)
    questions = [x for x in everything if x["relevant_ids"] and x["id"] in parsed]
    with get_conn() as conn:
        results = EXPERIMENTS[name](conn, questions, parsed)
    report = (f"# Experiment: {name} ({SPLIT}, {len(questions)} questions with an answer)\n\n"
              f"{table(results)}\n")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"experiment_{name}.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
