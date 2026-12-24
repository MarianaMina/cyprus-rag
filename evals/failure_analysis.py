"""Sort the weak dev questions into piles (Step 17). Free: uses saved parses and local search.

For every answerable dev question where hybrid+rerank (with Claude's filters) found less than
the best possible, ask in code, in this order:
  1. filter too strict : some truly relevant listing does not pass the filters Claude wrote
  2. filter missing    : the golden rule has a hard condition that Claude's form lacks
  3. ranking miss      : the filters are fine, but wanted listings (mostly a "vibe" such as cozy,
                         luxury, quiet) were not ranked into the top 10
Run:  uv run python evals/failure_analysis.py     (dev questions only)
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run_retrieval import RESULTS, load_questions, parse_all, score  # noqa: E402

from cyprus_rag.db import get_conn
from cyprus_rag.rerank import Reranker, search_and_rerank

RULE_TO_FORM = {"district": "district", "type": "type", "max_price": "max_price", "min_price": "min_price",
                "min_bedrooms": "min_bedrooms", "max_bedrooms": "max_bedrooms"}


def missing_conditions(rule_filters: dict, form) -> list[str]:
    """Hard conditions the golden rule has that Claude's form does not."""
    lost = []
    for key, value in rule_filters.items():
        if key == "features":
            lost += [f"feature {f}" for f in value if f not in [x.value for x in form.features]]
        elif getattr(form, key, None) is None:
            lost.append(key)
    return lost


def main() -> None:
    questions = [x for x in load_questions() if x["relevant_ids"]]
    parsed = parse_all(questions)
    reranker, rows = Reranker(), []
    with get_conn() as conn:
        for x in questions:
            p = parsed[x["id"]]
            relevant = set(x["relevant_ids"])
            where, params = p.filters.to_sql()
            pool = {r[0] for r in conn.execute(f"SELECT id FROM listings {where}", params).fetchall()}
            found = [h["id"] for h in search_and_rerank(conn, p.semantic_query, k=10, filters=p.filters,
                                                         reranker=reranker)]
            s = score(found, relevant)
            if s["capped recall@10"] >= 1.0:
                continue
            outside = len(relevant - pool)
            lost = missing_conditions(x["rule"].get("filters", {}), p.filters)
            kind = ("filter too strict" if outside else "filter missing" if lost else "ranking miss")
            rows.append({"id": x["id"], "category": x["category"], "kind": kind, "question": x["question"],
                         "relevant": len(relevant), "pool": len(pool), "relevant_outside_pool": outside,
                         "missing": lost, "vibes": x["rule"].get("vibes", []),
                         "capped": round(s["capped recall@10"], 2), "P@5": s["P@5"]})
    rows.sort(key=lambda r: r["capped"])
    out = ["| id | category | cause | capped recall | relevant / pool | detail | question |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        detail = ", ".join(r["missing"]) or (f"{r['relevant_outside_pool']} outside pool" if r["relevant_outside_pool"]
                                             else "vibe: " + "/".join(r["vibes"]) if r["vibes"] else "-")
        out.append(f"| {r['id']} | {r['category']} | {r['kind']} | {r['capped']} | {r['relevant']} / {r['pool']} "
                   f"| {detail} | {r['question'][:55]} |")
    counts = {k: sum(r["kind"] == k for r in rows) for k in ("filter too strict", "filter missing", "ranking miss")}
    report = (f"# Weak dev questions ({len(rows)} of {len(questions)}), sorted by cause\n\n"
              f"{counts}\n\n" + "\n".join(out) + "\n")
    (RESULTS / "failure_dev.md").write_text(report, encoding="utf-8")
    (RESULTS / "failure_dev.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
