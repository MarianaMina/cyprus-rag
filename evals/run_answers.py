"""Write the assistant's answer for every golden question and run the code checks (Step 15, layer 1).

Follows the real path: parse the question, search with filters, rerank, write an answer, check it.
If the parser asks for a budget, that question IS the assistant's reply. Answers are saved, so
only new or changed ones cost money. Dev questions only; the held-out ones are for the end.

Run:  uv run python evals/run_answers.py
"""

import hashlib
import json
import runpy
from collections import Counter
from pathlib import Path

import anthropic

from cyprus_rag.answer import MODEL, SYSTEM_PROMPT, check_answer, fetch_listings, generate_answer
from cyprus_rag.db import get_conn
from cyprus_rag.rerank import Reranker, search_and_rerank

retrieval = runpy.run_path(str(Path(__file__).with_name("run_retrieval.py")), run_name="functions_only")
RESULTS = retrieval["RESULTS"]
OUT = RESULTS / f"answers_{retrieval['SPLIT']}.json"


def main() -> None:
    questions = retrieval["load_questions"]()
    parsed = retrieval["parse_all"](questions)
    saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    client, reranker = anthropic.Anthropic(), Reranker()
    real_create, calls, dollars = client.beta.messages.create, 0, 0.0

    def counted(**kwargs):
        nonlocal calls, dollars
        response = real_create(**kwargs)
        calls += 1
        dollars += response.usage.input_tokens * 4e-6 + response.usage.output_tokens * 20e-6
        return response

    client.beta.messages.create = counted
    with get_conn() as conn:
        for x in questions:
            form = parsed[x["id"]]
            key = hashlib.sha256(json.dumps([MODEL, SYSTEM_PROMPT, x["question"], form.model_dump(mode="json")],
                                            sort_keys=True).encode()).hexdigest()
            if saved.get(x["id"], {}).get("key") == key:
                continue
            if form.clarifying_question:  # the assistant asks instead of searching
                ids, answer = [], form.clarifying_question
            else:
                hits = search_and_rerank(conn, form.semantic_query, filters=form.filters, reranker=reranker)
                rows = fetch_listings(conn, [h["id"] for h in hits])
                ids = [r["id"] for r in rows]
                answer = generate_answer(x["question"], rows, client=client)
            rows = fetch_listings(conn, ids)
            check = check_answer(answer, x["question"], rows)
            saved[x["id"]] = {"key": key, "question": x["question"], "category": x["category"],
                              "listing_ids": ids, "answer": answer,
                              "asked_for_budget": bool(form.clarifying_question),
                              "layer1_ok": check.ok, "unknown_ids": check.unknown_ids,
                              "unknown_numbers": check.unknown_numbers}
            OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"answers written this run: {calls}, cost about ${dollars:.2f}")
    with get_conn() as conn:  # checked again every run, so a better check applies to saved answers too
        for r in saved.values():
            check = check_answer(r["answer"], r["question"], fetch_listings(conn, r["listing_ids"]))
            r.update(layer1_ok=check.ok, unknown_ids=check.unknown_ids, unknown_numbers=check.unknown_numbers)
    OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    rows = [saved[x["id"]] for x in questions]
    print(f"\nlayer 1 (code checks) passed: {sum(r['layer1_ok'] for r in rows)} of {len(rows)}")
    print("asked for the budget:", sum(r["asked_for_budget"] for r in rows))
    print("by category:", dict(Counter(r["category"] for r in rows if not r["layer1_ok"])), "failed")
    for r in rows:
        if not r["layer1_ok"]:
            print(f"\n  {r['question']}\n     ids: {r['unknown_ids']}  numbers: {r['unknown_numbers'][:3]}")


if __name__ == "__main__":
    main()
