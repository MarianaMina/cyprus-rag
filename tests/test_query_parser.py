"""Parser tests with a fake Claude, so they cost nothing and need no API key."""

from types import SimpleNamespace

import pytest

from cyprus_rag.filters import Filters
from cyprus_rag.query_parser import ParsedQuery, ParseError, parse_query


class FakeClient:
    """Stands in for anthropic.Anthropic: replies with the given JSON texts, in order."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.calls = 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        self.calls += 1
        parsed = kwargs["output_format"].model_validate_json(self.replies.pop(0))
        return SimpleNamespace(stop_reason="end_turn", parsed_output=parsed)


GOOD = '{"filters": {"district": "Limassol", "max_price": 200000}, "semantic_query": "flat"}'
BAD = '{"filters": {"district": "Athens"}, "semantic_query": "flat"}'


def test_good_reply_becomes_filters():
    result = parse_query("flat in Limassol under 200k", client=FakeClient(GOOD))
    assert isinstance(result, ParsedQuery)
    assert result.filters.max_price == 200000


def test_bad_reply_is_retried():
    client = FakeClient(BAD, GOOD)
    assert parse_query("flat in Limassol", client=client).filters.district == "Limassol"
    assert client.calls == 2


def test_two_bad_replies_give_up():
    client = FakeClient(BAD, BAD)
    with pytest.raises(ParseError):
        parse_query("flat in Athens", client=client)
    assert client.calls == 2


def test_excluded_feature_becomes_sql():
    reply = '{"filters": {"type": "villa", "exclude_features": ["pool"]}, "semantic_query": "villa"}'
    where, params = parse_query("villa without a pool", client=FakeClient(reply)).filters.to_sql()
    assert "IS FALSE" in where
    assert params["f_exclude"] == ["pool"]


def test_feature_cannot_be_required_and_excluded():
    with pytest.raises(ValueError):
        Filters(features=["pool"], exclude_features=["pool"])


def test_model_must_write_every_box():
    """Optional boxes let the model skip the price (see Filters.model_config)."""
    schema = ParsedQuery.model_json_schema()["$defs"]["Filters"]
    assert schema["required"] == list(schema["properties"])
