"""How often does the judge agree with the human marks? (Step 15)

Reads evals/labeling/label_me.md (human marks), key.json and results/judge_dev.json.
Run:  uv run python evals/score_judge.py
"""

import json
import re
from pathlib import Path

LABELS = Path("evals/labeling")
RESULTS = Path("evals/results")
BOXES = ["grounded", "answers_question", "follows_expectations"]
YES, NO = {"y", "yes"}, {"n", "no"}


def read_marks(text: str) -> tuple[dict[int, dict[str, bool | None]], list[str]]:
    """{item: {box: True | False | None}} and a list of lines we could not understand."""
    marks, unclear = {}, []
    for number, body in re.findall(r"^## (\d+)\n(.*?)(?=^## \d+\n|\Z)", text, re.S | re.M):
        item = {}
        for box in BOXES:
            value = re.search(rf"^{box}:[ \t]*(.*)$", body, re.M)
            word = value.group(1).strip().lower().strip(".") if value else ""  # the WHOLE line must be y or n
            if word in YES:
                item[box] = True
            elif word in NO:
                item[box] = False
            elif word not in ("", "-"):
                unclear.append(f"item {number}, {box}: {word!r}")
        marks[int(number)] = item
    return marks, unclear


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    """Agreement beyond chance. 1 = perfect, 0 = no better than guessing the common answer."""
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    p_a, p_b = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    expected = p_a * p_b + (1 - p_a) * (1 - p_b)
    return None if expected == 1 else (observed - expected) / (1 - expected)


def main() -> None:
    marks, unclear = read_marks((LABELS / "label_me.md").read_text(encoding="utf-8"))
    key = json.loads((LABELS / "key.json").read_text(encoding="utf-8"))
    judge = json.loads((RESULTS / "judge_dev.json").read_text(encoding="utf-8"))
    lines = [f"# Judge vs human ({len(marks)} answers prepared)\n"]
    if unclear:
        lines.append("Could not read: " + "; ".join(unclear) + "\n")
    disagreements = []
    lines.append("| box | marked by you | agree | agreement | kappa | you y / judge n | you n / judge y |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for box in BOXES:
        pairs = []
        for number, item in marks.items():
            verdict = judge[key[str(number)]]
            if item.get(box) is not None and verdict[box] is not None:
                pairs.append((item[box], verdict[box]))
                if item[box] != verdict[box]:
                    disagreements.append((number, box, item[box], verdict))
        if not pairs:
            lines.append(f"| {box} | 0 | | | | | |")
            continue
        agree = sum(a == b for a, b in pairs)
        k = kappa(pairs)
        lines.append(f"| {box} | {len(pairs)} | {agree} | {agree / len(pairs):.0%} | "
                     f"{'n/a' if k is None else f'{k:.2f}'} | {sum(a and not b for a, b in pairs)} | "
                     f"{sum(b and not a for a, b in pairs)} |")
    lines.append("\n## Disagreements\n")
    for number, box, human, verdict in sorted(disagreements):
        lines.append(f"**Item {number}** ({verdict['question']}), box `{box}`: you said "
                     f"**{'y' if human else 'n'}**, judge said **{'y' if verdict[box] else 'n'}**.\n"
                     f"Judge's reason: {verdict[box + '_reason']}\n")
    report = "\n".join(lines)
    (RESULTS / "judge_agreement.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
