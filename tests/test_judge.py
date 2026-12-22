"""Judge plumbing with a fake Claude (free). Whether the judge is any good is measured in Step 15."""

from types import SimpleNamespace

import pytest

from cyprus_rag.judge import JudgeError, Verdict, expectations, judge_answer

VERDICT = ('{"grounded": true, "grounded_reason": "ok", "answers_question": true, '
           '"answers_question_reason": "ok", "follows_expectations": null, "follows_expectations_reason": "n/a"}')


class FakeClaude:
    def __init__(self, stop_reason="end_turn"):
        self.seen = None
        self.stop_reason = stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        self.seen = kwargs["messages"][0]["content"]
        parsed = kwargs["output_format"].model_validate_json(VERDICT)
        return SimpleNamespace(stop_reason=self.stop_reason, parsed_output=parsed)


ROW = {"id": "listing_1", "title": "Flat", "type": "apartment", "district": "Limassol", "area": "X",
       "price": 100000, "bedrooms": 1, "bathrooms": 1, "size_m2": 50, "features": [], "description": "Nice."}


def test_judge_sees_listings_expectations_and_answer():
    claude = FakeClaude()
    verdict = judge_answer("flat?", [ROW], "A flat [listing_1].", "Nothing special", client=claude)
    assert isinstance(verdict, Verdict) and verdict.grounded
    assert all(part in claude.seen for part in ('<listing id="listing_1">', "<expectations>", "A flat [listing_1]."))


def test_a_refused_judgement_is_an_error():
    with pytest.raises(JudgeError):
        judge_answer("q", [ROW], "a", "e", client=FakeClaude(stop_reason="refusal"))


def test_expectations_come_from_the_golden_labels():
    assert "nothing matches" in expectations({"relevant_ids": [], "unverifiable": []})
    assert "cannot confirm" in expectations({"relevant_ids": ["a"], "unverifiable": ["pets allowed"]})
    assert "asks for the budget" in expectations({"relevant_ids": ["a"], "expect_clarification": True})
    assert "Nothing special" in expectations({"relevant_ids": ["a"], "unverifiable": []})
