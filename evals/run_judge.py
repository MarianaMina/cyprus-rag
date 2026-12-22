"""Run the LLM judge on the saved answers (Step 15, layer 2). Verdicts are saved; reruns are free.

Run:  uv run python evals/run_judge.py [--show]      (--show prints every failed verdict in full)
"""

import hashlib
import json
import runpy
import sys
from collections import defaultdict
from pathlib import Path

import anthropic

from cyprus_rag.answer import fetch_listings
from cyprus_rag.db import get_conn
from cyprus_rag.judge import MODEL, RUBRIC, JudgeError, expectations, judge_answer

retrieval = runpy.run_path(str(Path(__file__).with_name("run_retrieval.py")), run_name="functions_only")
RESULTS = retrieval["RESULTS"]
ANSWERS = RESULTS / f"answers_{retrieval['SPLIT']}.json"
OUT = RESULTS / f"judge_{retrieval['SPLIT']}.json"
BOXES = ["grounded", "answers_question", "follows_expectations"]


def main() -> None:
    golden = {x["id"]: x for x in retrieval["load_questions"]()}
    answers = json.loads(ANSWERS.read_text(encoding="utf-8"))
    saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    client = anthropic.Anthropic()
    real_parse, calls, dollars = client.beta.messages.parse, 0, 0.0

    def counted(**kwargs):
        nonlocal calls, dollars
        response = real_parse(**kwargs)
        calls += 1
        dollars += response.usage.input_tokens * 4e-6 + response.usage.output_tokens * 20e-6
        return response

    client.beta.messages.parse = counted
    with get_conn() as conn:
        for qid, a in answers.items():
            expected = expectations(golden[qid])
            key = hashlib.sha256(json.dumps([MODEL, RUBRIC, a["question"], a["answer"], a["listing_ids"], expected]).encode()).hexdigest()
            if saved.get(qid, {}).get("key") == key:
                continue
            try:
                verdict = judge_answer(a["question"], fetch_listings(conn, a["listing_ids"]), a["answer"], expected, client=client)
            except JudgeError as error:
                print(f"no verdict for {qid}: {error}")
                continue
            saved[qid] = {"key": key, "question": a["question"], "category": a["category"],
                          **verdict.model_dump()}
            OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"judge calls this run: {calls}, cost about ${dollars:.2f}\n")
    rows = list(saved.values())
    print(f"{'':<14}" + "".join(f"{b:>22}" for b in BOXES))
    for label, group in [("ALL", rows), *sorted(
            ((c, [r for r in rows if r["category"] == c]) for c in {r["category"] for r in rows}))]:
        cells = []
        for box in BOXES:
            graded = [r[box] for r in group if r[box] is not None]
            cells.append(f"{sum(graded)}/{len(graded)}")
        print(f"{label:<14}" + "".join(f"{c:>22}" for c in cells))
    for r in rows:
        failed = [b for b in BOXES if r[b] is False]
        if failed:
            print(f"\nFAIL {failed}  {r['question']}")
            if "--show" in sys.argv:
                for b in failed:
                    print(f"   {b}: {r[b + '_reason']}")


if __name__ == "__main__":
    main()
