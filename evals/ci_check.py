"""Small, free retrieval check meant for CI (Step 18).

Runs the real search (Claude's saved form -> hybrid search -> rerank) on a fixed subset of
20 dev questions and prints the scores.

It never calls Claude. It reads the replies saved in evals/results/parsed_dev.json. If a
saved reply is missing (someone changed the parser prompt or schema), it stops and says so,
because the saved replies no longer describe the code. Then run the paid eval once:
    uv run python evals/run_retrieval.py --parsed
and commit the new parsed_dev.json.

Run:  uv run python evals/ci_check.py
"""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

from cyprus_rag.db import get_conn
from cyprus_rag.metrics import capped_recall_at_k, precision_at_k, reciprocal_rank
from cyprus_rag.query_parser import MODEL, SYSTEM_PROMPT, ParsedQuery
from cyprus_rag.rerank import Reranker, search_and_rerank

GOLDEN = Path("evals/golden.jsonl")
SAVED = Path("evals/results/parsed_dev.json")
PER_CATEGORY = 4  # 5 categories x 4 = 20 questions

# Floors, set about 0.07 under the scores measured on these 20 questions (P@5 0.820,
# capped recall 0.855, MRR 0.879). One question changing rank moves a score by 0.01-0.05,
# so the gap lets normal wobble pass but catches real drops: dropping the filters gave
# P@5 0.57 on all 54 dev questions (Step 16). Raise a floor only after a change that really improved the scores.
FLOORS = {"P@5": 0.75, "capped recall@10": 0.78, "MRR": 0.80}


def pick_subset() -> list[dict]:
    """Every dev question that has an answer, then evenly spaced picks inside each category.

    The picks depend only on the question ids, never on scores, so nobody can choose
    questions that happen to look good.
    """
    dev = [x for x in map(json.loads, GOLDEN.read_text(encoding="utf-8").splitlines())
           if x["split"] == "dev" and x["relevant_ids"]]
    by_category = defaultdict(list)
    for x in sorted(dev, key=lambda x: x["id"]):
        by_category[x["category"]].append(x)
    chosen = []
    for category in sorted(by_category):
        group = by_category[category]
        step = len(group) / PER_CATEGORY
        chosen += [group[int(i * step)] for i in range(PER_CATEGORY)]
    return chosen


def saved_form(question: str, saved: dict) -> ParsedQuery | None:
    version = json.dumps([MODEL, SYSTEM_PROMPT, ParsedQuery.model_json_schema()], sort_keys=True)
    key = hashlib.sha256(f"{version}|{question}".encode()).hexdigest()
    return ParsedQuery.model_validate(saved[key]) if key in saved else None


def measure() -> dict[str, float]:
    saved = json.loads(SAVED.read_text(encoding="utf-8"))
    questions = pick_subset()
    forms = {x["id"]: saved_form(x["question"], saved) for x in questions}
    missing = [i for i, form in forms.items() if form is None]
    if missing:
        sys.exit(f"No saved Claude reply for {missing}. The parser prompt or schema changed.\n"
                 "Run `uv run python evals/run_retrieval.py --parsed` (paid, about $0.60) and commit "
                 "evals/results/parsed_dev.json.")
    reranker, rows = Reranker(), []
    with get_conn() as conn:
        for x in questions:
            form = forms[x["id"]]
            hits = search_and_rerank(conn, form.semantic_query, k=10, filters=form.filters, reranker=reranker)
            found, relevant = [h["id"] for h in hits], set(x["relevant_ids"])
            rows.append({"P@5": precision_at_k(found, relevant, 5),
                         "capped recall@10": capped_recall_at_k(found, relevant, 10),
                         "MRR": reciprocal_rank(found, relevant)})
    return {name: mean(r[name] for r in rows) for name in rows[0]}


def failures(scores: dict[str, float]) -> list[str]:
    """One message per score that fell below its floor."""
    return [f"{name} is {scores[name]:.3f}, below the floor of {floor}"
            for name, floor in FLOORS.items() if scores[name] < floor]


if __name__ == "__main__":
    scores = measure()
    for name, floor in FLOORS.items():
        print(f"{name}: {scores[name]:.3f}  (floor {floor})")
    problems = failures(scores)
    if problems:
        sys.exit("REGRESSION:\n  " + "\n  ".join(problems))
    print("OK: all scores are above their floors.")
