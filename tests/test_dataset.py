import json
from collections import Counter
from pathlib import Path

import pytest

from cyprus_rag.generate import PPM2, generate
from cyprus_rag.schema import DatasetRow

DATA = Path(__file__).parent.parent / "data" / "listings.jsonl"


@pytest.fixture(scope="module")
def rows():
    assert DATA.exists(), "run: uv run python -m cyprus_rag.generate"
    return [DatasetRow.model_validate_json(line) for line in DATA.read_text(encoding="utf-8").splitlines()]


def test_size_and_unique_ids(rows):
    assert 1000 <= len(rows) <= 3000
    ids = [r.listing.id for r in rows]
    assert len(ids) == len(set(ids))


def test_no_missing_text(rows):
    for r in rows:
        assert r.listing.title.strip() and len(r.listing.description) >= 20


def test_prices_plausible_per_m2(rows):
    for r in rows:
        l = r.listing
        ppm2 = l.price / l.size_m2
        assert 0.4 * PPM2[l.district] < ppm2 < 3.5 * PPM2[l.district], l.id


def test_mentioned_features_are_true_features(rows):
    for r in rows:
        assert set(r.truth.mentioned_features) <= set(r.listing.features)


def test_variety(rows):
    assert len(Counter(r.truth.style for r in rows)) == 6
    assert len({r.listing.description for r in rows}) > 0.95 * len(rows)
    assert {r.listing.description_language.value for r in rows} == {"en", "el", "mixed"}


def test_generator_is_deterministic():
    a = [r.model_dump_json() for r in generate(50, 7)]
    b = [r.model_dump_json() for r in generate(50, 7)]
    assert a == b
