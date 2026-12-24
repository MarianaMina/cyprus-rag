"""The CI gate's own logic: picks, and when it says stop."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "evals"))

import ci_check  # noqa: E402


def test_subset_is_20_questions_with_answers_from_dev_only():
    subset = ci_check.pick_subset()
    assert len(subset) == 20
    assert len({x["id"] for x in subset}) == 20
    assert all(x["split"] == "dev" and x["relevant_ids"] for x in subset)


def test_subset_is_the_same_every_time():
    assert [x["id"] for x in ci_check.pick_subset()] == [x["id"] for x in ci_check.pick_subset()]


def test_gate_passes_when_scores_are_at_or_above_the_floors():
    assert ci_check.failures(dict(ci_check.FLOORS)) == []


def test_gate_names_every_score_that_fell_below_its_floor():
    scores = {"P@5": 0.57, "capped recall@10": 0.9, "MRR": 0.5}
    problems = ci_check.failures(scores)
    assert len(problems) == 2
    assert "P@5" in problems[0] and "MRR" in problems[1]
