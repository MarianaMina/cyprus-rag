"""The answer key must agree with the database, or the scores would be wrong."""

import json
from pathlib import Path

import pytest

from cyprus_rag.db import get_conn
from cyprus_rag.filters import Filters
from cyprus_rag.golden import Rule, load_dataset

ROWS = load_dataset()


@pytest.mark.parametrize("filters", [
    Filters(district="Larnaca", features=["garden"], max_price=300000),
    Filters(type="villa", exclude_features=["pool"]),
    Filters(min_bedrooms=3, max_bedrooms=3, min_price=200000),
    Filters(district="Paphos", type="apartment", features=["pool", "sea_view"]),
])
def test_python_rule_matches_the_same_listings_as_sql(filters):
    where, params = filters.to_sql()
    with get_conn() as conn:
        from_sql = {r[0] for r in conn.execute(f"SELECT id FROM listings {where}", params).fetchall()}
    assert from_sql == set(Rule(filters=filters).relevant_ids(ROWS))


def test_vibes_come_from_the_hidden_truth():
    ids = Rule(vibes=["quiet"]).relevant_ids(ROWS)
    assert 0 < len(ids) < len(ROWS)


def test_impossible_rule_has_no_answer():
    assert Rule(filters=Filters(district="Nicosia", max_price=1000)).relevant_ids(ROWS) == []


def test_either_or_rules():
    either = Rule(any_features=["balcony", "garden"]).relevant_ids(ROWS)
    both = Rule(filters=Filters(features=["balcony", "garden"])).relevant_ids(ROWS)
    assert set(both) < set(either)
    assert Rule(impossible=True).relevant_ids(ROWS) == []


def golden():
    path = Path("evals/golden.jsonl")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_saved_answer_key_is_up_to_date():
    for item in golden():
        assert item["relevant_ids"] == Rule.model_validate(item["rule"]).relevant_ids(ROWS), item["question"]


def test_both_splits_have_every_category_and_no_question_twice():
    items = golden()
    categories = {x["category"] for x in items}
    for split in ("dev", "held_out"):
        assert {x["category"] for x in items if x["split"] == split} == categories
    assert len({x["question"] for x in items}) == len(items) >= 100
