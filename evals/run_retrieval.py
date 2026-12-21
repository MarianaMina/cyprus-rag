"""Score each search mode on the golden questions (Step 14).

Two setups:
  no filters (free): every mode gets the raw question text.
  --parsed: Claude turns each question into filters + search text first, as the real assistant
            does. Replies are saved, so only new or changed ones cost money.

No-answer questions are left out of the scores, because without filters search always returns
something. With --parsed we also count how often the filters correctly leave nothing.

Run:  uv run python evals/run_retrieval.py [--parsed]     (dev questions only)
The held-out questions are for the very end.
"""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

import anthropic

from cyprus_rag.db import get_conn
from cyprus_rag.filters import Filters
from cyprus_rag.hybrid import hybrid_search
from cyprus_rag.keyword import keyword_search
from cyprus_rag.metrics import capped_recall_at_k, precision_at_k, recall_at_k, reciprocal_rank
from cyprus_rag.query_parser import MODEL, SYSTEM_PROMPT, ParsedQuery, ParseError, parse_query
from cyprus_rag.rerank import Reranker, search_and_rerank
from cyprus_rag.vector import vector_search

SPLIT = "dev"
RESULTS = Path("evals/results")


def load_questions() -> list[dict]:
    lines = Path("evals/golden.jsonl").read_text(encoding="utf-8").splitlines()
    return [x for x in map(json.loads, lines) if x["split"] == SPLIT]


def parse_all(questions: list[dict]) -> dict[str, ParsedQuery]:
    """Claude's form for each question, read from disk when the same instructions produced it."""
    path = RESULTS / f"parsed_{SPLIT}.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    version = json.dumps([MODEL, SYSTEM_PROMPT, ParsedQuery.model_json_schema()], sort_keys=True)
    client, parsed, calls, dollars = anthropic.Anthropic(), {}, 0, 0.0
    real_parse = client.beta.messages.parse

    def counted(**kwargs):
        nonlocal calls, dollars
        response = real_parse(**kwargs)
        calls += 1
        dollars += response.usage.input_tokens * 4e-6 + response.usage.output_tokens * 20e-6
        return response

    client.beta.messages.parse = counted
    RESULTS.mkdir(parents=True, exist_ok=True)
    for x in questions:
        key = hashlib.sha256(f"{version}|{x['question']}".encode()).hexdigest()
        if key not in saved:
            try:
                saved[key] = parse_query(x["question"], client=client).model_dump(mode="json")
            except ParseError as error:
                print(f"could not parse {x['id']}: {error}")
                continue
            path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")  # keep what we paid for
        parsed[x["id"]] = ParsedQuery.model_validate(saved[key])
    print(f"Claude calls this run: {calls}, cost about ${dollars:.2f}")
    return parsed


def score(found: list[str], relevant: set[str]) -> dict[str, float]:
    return {
        "P@5": precision_at_k(found, relevant, 5),
        "recall@10": recall_at_k(found, relevant, 10),
        "capped recall@10": capped_recall_at_k(found, relevant, 10),
        "MRR": reciprocal_rank(found, relevant),
    }


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--parsed", action="store_true")
    use_parser = args.parse_args().parsed
    reranker = Reranker()
    modes = {  # name -> function returning the top 10
        "keyword": lambda c, q, f: keyword_search(c, q, k=10, filters=f),
        "vector": lambda c, q, f: vector_search(c, q, k=10, filters=f),
        "hybrid": lambda c, q, f: hybrid_search(c, q, k=10, filters=f),
        "hybrid+rerank": lambda c, q, f: search_and_rerank(c, q, k=10, filters=f, reranker=reranker),
    }
    everything = load_questions()
    parsed = parse_all(everything) if use_parser else {}
    questions = [x for x in everything if x["relevant_ids"] and (not use_parser or x["id"] in parsed)]
    unanswerable = [x for x in everything if not x["relevant_ids"] and x["id"] in parsed]
    records = []
    with get_conn() as conn:
        for x in questions:
            relevant = set(x["relevant_ids"])
            text, filters = x["question"], Filters()
            if use_parser:
                text, filters = parsed[x["id"]].semantic_query, parsed[x["id"]].filters
            for mode, search in modes.items():
                found = [h["id"] for h in search(conn, text, filters)]
                records.append({"id": x["id"], "category": x["category"], "mode": mode,
                                "found": found, **score(found, relevant)})

        left_empty = sum(
            not hybrid_search(conn, parsed[x["id"]].semantic_query, filters=parsed[x["id"]].filters)
            for x in unanswerable)

    def average(measure: str, mode: str, category: str | None = None) -> str:
        values = [r[measure] for r in records
                  if r["mode"] == mode and (category is None or r["category"] == category)]
        return f"{mean(values):.2f}"

    measures = ["P@5", "recall@10", "capped recall@10", "MRR"]
    overall = table(["mode", *measures], [[m, *(average(k, m) for k in measures)] for m in modes])
    categories = sorted({x["category"] for x in questions})
    by_category = table(
        ["category", "questions", *modes],
        [[c, str(sum(x["category"] == c for x in questions)), *(average("capped recall@10", m, c) for m in modes)]
         for c in categories])

    name = "parsed_filters" if use_parser else "no_filters"
    report = (f"# Retrieval, {name.replace('_', ' ')} ({SPLIT}, {len(questions)} questions with an answer)\n\n"
              f"{overall}\n\n## Capped recall@10 by category\n\n{by_category}\n")
    if use_parser:
        asked = sum(bool(parsed[x["id"]].clarifying_question) for x in everything if x["id"] in parsed)
        report += (f"\nNo-answer questions where the filters left nothing: {left_empty} of {len(unanswerable)}."
                   f"\nQuestions where the parser asked for a budget: {asked} (scored as if searched).\n")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"retrieval_{SPLIT}_{name}.md").write_text(report, encoding="utf-8")
    (RESULTS / f"retrieval_{SPLIT}_{name}.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
