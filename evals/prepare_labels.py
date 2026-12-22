"""Prepare the 30 answers for a human to mark (Step 15). The judge's verdicts are NOT shown.

Picks 30 of the 62 dev answers at random (fixed seed), always including the two the judge failed
so that its disagreements get a human look, then shuffles so position gives nothing away.
Writes evals/labeling/label_me.md (to read and fill in) and evals/labeling/key.json (item -> id).

Run:  uv run python evals/prepare_labels.py
"""

import json
import random
import runpy
from pathlib import Path

from cyprus_rag.answer import fetch_listings
from cyprus_rag.db import get_conn
from cyprus_rag.judge import expectations

retrieval = runpy.run_path(str(Path(__file__).with_name("run_retrieval.py")), run_name="functions_only")
RESULTS = retrieval["RESULTS"]
OUT = Path("evals/labeling")
HOW_MANY, SEED = 30, 7

INTRO = """# Mark 30 answers

For each answer, write **y** or **n** after each colon. Do not look at any judge results first.
You can stop and come back: unfilled lines are simply skipped.

**grounded**: y only if EVERY fact about a property (price, size, bedrooms, place, features) is
written in that property's listing below. One invented or wrong detail makes it **n**. Quoting a
seller's claim and saying it is the seller's is fine. An answer that states no facts is **y**.

**answers_question**: y if the answer deals with what was asked, using the listings, or explains
properly why the listings cannot answer it. **n** if it ignores or dodges the question.

**follows_expectations**: y if the answer does what "A good answer must" says for that question.
It is already filled with **-** when there is nothing special to check.

Judge the answer as written, not what you would have written.

---
"""


def card(row: dict) -> str:
    return (f"- **{row['id']}**: {row['title']}, €{row['price']:,}, {row['bedrooms']} bed, {row['bathrooms']} bath, "
            f"{row['size_m2']} m², {row['area']} ({row['district']}). Features: {', '.join(row['features']) or 'none'}.\n"
            f"  _{row['description']}_")


def main() -> None:
    golden = {x["id"]: x for x in retrieval["load_questions"]()}
    answers = json.loads((RESULTS / "answers_dev.json").read_text(encoding="utf-8"))
    judged = json.loads((RESULTS / "judge_dev.json").read_text(encoding="utf-8"))
    failed = sorted(i for i, v in judged.items() if False in (v["grounded"], v["answers_question"], v["follows_expectations"]))
    rest = sorted(set(answers) - set(failed))
    random.Random(SEED).shuffle(rest)
    chosen = failed + rest[:HOW_MANY - len(failed)]
    random.Random(SEED + 1).shuffle(chosen)

    OUT.mkdir(parents=True, exist_ok=True)
    parts, key = [INTRO], {}
    with get_conn() as conn:
        for number, qid in enumerate(chosen, 1):
            key[number] = qid
            a, expected = answers[qid], expectations(golden[qid])
            rows = fetch_listings(conn, a["listing_ids"])
            quoted = "\n".join("> " + line for line in a["answer"].splitlines())
            parts.append(
                f"## {number}\n\n**Question:** {a['question']}\n\n**A good answer must:** {expected}\n\n"
                f"**Listings the assistant was given:**\n\n" + ("\n".join(card(r) for r in rows) or "_none (it asked a question instead)_") +
                f"\n\n**Answer:**\n\n{quoted}\n\n**Your marks:**\n\n"
                f"grounded: \nanswers_question: \nfollows_expectations: {'-' if expected.startswith('Nothing special') else ''}\n\n---\n")
    (OUT / "label_me.md").write_text("\n".join(parts), encoding="utf-8")
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"{len(chosen)} answers written to {OUT / 'label_me.md'}")


if __name__ == "__main__":
    main()
