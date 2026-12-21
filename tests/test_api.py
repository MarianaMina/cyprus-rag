"""The API from door to door: real database and search, pretend Claude and reranker (free)."""

import re
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from cyprus_rag.api import app, get_llm, get_reranker


class FakeClaude:
    """Fills in the given form, then writes an answer citing the first listing it was shown."""

    def __init__(self, form='{"filters": {"district": "Paphos"}, "semantic_query": "villa"}',
                 answer="Here is one [{first}].", error=None):
        self.form, self.answer, self.error = form, answer, error
        self.answer_calls = 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse, create=self._create))

    def _parse(self, **kwargs):
        if self.error:
            raise self.error
        parsed = kwargs["output_format"].model_validate_json(self.form)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=parsed)

    def _create(self, **kwargs):
        self.answer_calls += 1
        first = re.search(r'<listing id="(listing_\d+)"', kwargs["messages"][0]["content"])[1]
        text = SimpleNamespace(type="text", text=self.answer.format(first=first))
        return SimpleNamespace(stop_reason="end_turn", content=[text])


class FakeReranker:
    def score(self, question, texts):
        return [-i for i in range(len(texts))]  # keep the order


def ask(claude, question="villa in Paphos"):
    app.dependency_overrides[get_llm] = lambda: claude
    app.dependency_overrides[get_reranker] = FakeReranker
    return TestClient(app).post("/ask", json={"question": question})


@pytest.fixture(autouse=True)
def remove_fakes():
    yield
    app.dependency_overrides.clear()


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_answer_comes_with_its_listing_and_filters():
    body = ask(FakeClaude()).json()
    assert len(body["listings"]) == 1 and body["listings"][0]["district"] == "Paphos"
    assert body["listings"][0]["id"] in body["answer"]
    assert body["filters"]["district"] == "Paphos"
    assert body["warnings"] == []


def test_made_up_listing_gives_a_warning():
    body = ask(FakeClaude(answer="Try [listing_999999].")).json()
    assert body["warnings"] == ["unknown listing: listing_999999"]


def test_clarifying_question_stops_before_the_answer():
    claude = FakeClaude(form='{"semantic_query": "flat", "clarifying_question": "Budget?"}')
    body = ask(claude).json()
    assert body["clarifying_question"] == "Budget?" and body["answer"] is None
    assert claude.answer_calls == 0


def test_nothing_found_does_not_call_claude_to_answer():
    claude = FakeClaude(form='{"filters": {"max_price": 1}, "semantic_query": "castle"}')
    assert "no listing" in ask(claude).json()["answer"]
    assert claude.answer_calls == 0


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_empty_or_huge_question_is_refused_before_claude(question):
    claude = FakeClaude(error=AssertionError("Claude must not be called"))
    assert ask(claude, question).status_code == 422


def test_timeout_gives_504_without_internal_details():
    error = anthropic.APITimeoutError(request=httpx2.Request("POST", "https://example.invalid"))
    response = ask(FakeClaude(error=error))
    assert response.status_code == 504
    assert response.json() == {"detail": "the language model took too long, try again"}


def test_database_down_gives_503(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://rag:rag@localhost:1/rag")
    assert ask(FakeClaude()).status_code == 503
    assert TestClient(app).get("/health").status_code == 503
