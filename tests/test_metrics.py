"""Tiny examples you can check by hand."""

from cyprus_rag.metrics import capped_recall_at_k, precision_at_k, recall_at_k, reciprocal_rank

CORRECT = {"A", "B", "C", "D"}
FOUND = ["X", "A", "B", "Y", "Z"]


def test_precision_two_of_five_shown():
    assert precision_at_k(FOUND, CORRECT, 5) == 0.4


def test_recall_two_of_four_correct():
    assert recall_at_k(FOUND, CORRECT, 5) == 0.5


def test_first_correct_in_second_place():
    assert reciprocal_rank(FOUND, CORRECT) == 0.5


def test_nothing_correct_scores_zero():
    assert reciprocal_rank(["X", "Y"], CORRECT) == 0.0
    assert precision_at_k([], CORRECT, 5) == 0.0


def test_empty_places_count_against_precision():
    assert precision_at_k(["A"], CORRECT, 5) == 0.2


def test_capped_recall_can_reach_one_when_there_are_many_correct():
    many = {str(n) for n in range(489)}
    top = [str(n) for n in range(10)]
    assert recall_at_k(top, many, 10) == 10 / 489
    assert capped_recall_at_k(top, many, 10) == 1.0
