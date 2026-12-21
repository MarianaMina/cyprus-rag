"""The front door (Step 12): a web API around the assistant.

Run:  uv run uvicorn cyprus_rag.api:app --reload
Then open http://127.0.0.1:8000/docs
"""

import logging
import time
from functools import lru_cache
from typing import Annotated, Literal

import anthropic
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints

from .answer import LISTING_ID, AnswerError, check_answer, fetch_listings, generate_answer
from .db import get_conn
from .filters import Filters
from .query_parser import ParseError, parse_query
from .rerank import Reranker, search_and_rerank

app = FastAPI(title="Cyprus Real Estate Assistant")
log = logging.getLogger("uvicorn.error")  # shows up in the server terminal

LLM_TIMEOUT_SECONDS = 30  # per try; the library would otherwise wait 10 minutes
LLM_RETRIES = 1


# ---- the forms: what comes in and what goes out ----

class AskRequest(BaseModel):
    # the length limit stops someone sending a book, which we would pay the LLM to read
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class CitedListing(BaseModel):
    id: str
    title: str
    district: str
    area: str
    price: int


class AskResponse(BaseModel):
    answer: str | None = None
    clarifying_question: str | None = None  # set instead of an answer when we need the budget
    listings: list[CitedListing] = []  # the ones the answer cites, so a person can check them
    filters: Filters  # how the question was understood, for debugging
    semantic_query: str
    warnings: list[str] = []  # anything the code check could not confirm
    latency_ms: int


class Health(BaseModel):
    status: Literal["ok"] = "ok"


# ---- what /ask needs; tests swap these for pretend ones ----

@lru_cache  # one of each for the whole server: loading the model again per question would be slow
def get_reranker() -> Reranker:
    return Reranker()


@lru_cache
def get_llm() -> anthropic.Anthropic:
    return anthropic.Anthropic(timeout=LLM_TIMEOUT_SECONDS, max_retries=LLM_RETRIES)


# ---- when things break: a clear reply for the person, the details in our log ----

FAILURES = {  # error: (status code, what the person is told)
    anthropic.APITimeoutError: (504, "the language model took too long, try again"),
    anthropic.APIConnectionError: (502, "could not reach the language model"),
    anthropic.RateLimitError: (503, "the language model is busy, try again shortly"),
    anthropic.APIStatusError: (502, "the language model returned an error"),
    ParseError: (502, "could not understand the question, try rephrasing it"),
    AnswerError: (502, "could not write an answer, try again"),
    psycopg.OperationalError: (503, "database unreachable"),
}


def _failure(request: Request, error: Exception) -> JSONResponse:
    status, message = next(FAILURES[kind] for kind in type(error).__mro__ if kind in FAILURES)
    log.error("%s failed with %s: %s", request.url.path, type(error).__name__, error)
    return JSONResponse(status_code=status, content={"detail": message})


for kind in FAILURES:
    app.add_exception_handler(kind, _failure)


# ---- the doors ----

@app.get("/health")
def health() -> Health:
    """Is the service up, and can it reach the database? Costs nothing."""
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="database unreachable")
    return Health()


@app.post("/ask")
def ask(request: AskRequest,
        llm: anthropic.Anthropic = Depends(get_llm),
        reranker: Reranker = Depends(get_reranker)) -> AskResponse:
    """question -> filters -> search -> rerank -> written answer -> code check."""
    start = time.perf_counter()

    def respond(**fields) -> AskResponse:
        reply = AskResponse(filters=parsed.filters, semantic_query=parsed.semantic_query,
                            latency_ms=round((time.perf_counter() - start) * 1000), **fields)
        # the question itself is not logged: people may type personal details into it
        log.info("ask: %d ms, filters=%s, cited=%s, warnings=%d, asked_back=%s", reply.latency_ms,
                 reply.filters.model_dump(mode="json", exclude_defaults=True),
                 [x.id for x in reply.listings], len(reply.warnings), reply.clarifying_question is not None)
        return reply

    parsed = parse_query(request.question, client=llm)
    if parsed.clarifying_question:  # do not search on a guess; the person answers and asks again
        return respond(clarifying_question=parsed.clarifying_question)

    with get_conn() as conn:
        hits = search_and_rerank(conn, parsed.semantic_query, filters=parsed.filters, reranker=reranker)
        rows = fetch_listings(conn, [h["id"] for h in hits])
    # the database connection is closed before the slow answer call

    answer = generate_answer(request.question, rows, client=llm)
    check = check_answer(answer, request.question, rows)
    cited = {i.lower() for i in LISTING_ID.findall(answer)}
    return respond(
        answer=answer,
        listings=[CitedListing(**{k: r[k] for k in CitedListing.model_fields}) for r in rows if r["id"] in cited],
        warnings=[f"unknown listing: {i}" for i in check.unknown_ids]
                 + [f"unverified number {n}" for n in check.unknown_numbers],
    )
