# Cyprus Real Estate RAG Assistant

Property search assistant for Cyprus: answers natural-language questions
("3-bed near Limassol marina under 400k with a garden") with answers that cite real
listings, and **measures how good it is** (retrieval and answer evals).
The full plan is in `PLAN_real_estate_rag.md` (19 steps). Follow it one step at a time.

## Commit gate (mandatory)

Never run `git commit` without first:
1. Explaining what the change does and why it was written that way.
2. Asking me that step's checkpoint questions (from the plan) and waiting for my answers.
3. Asking "Do you want to commit this now? Anything you'd change?"
4. Getting my explicit "yes, commit".

If I can't answer a checkpoint question, do not commit. Re-explain with an analogy or a
smaller experiment. Use the commit message given in the plan for each step.

## Stack

- Python 3.11+, FastAPI, pytest, `uv` for the environment
- PostgreSQL + `pgvector` via Docker (`docker compose up -d`), config in `.env`
- Embeddings: multilingual model (Greek and English), reranker: cross-encoder
- LLM: Claude API (answer generation, query parsing, LLM-as-judge)
- Data: **synthetic** listings, with hidden ground-truth facts for evals

## Architecture (target)

query -> LLM parse into filters + semantic query -> hybrid retrieval (Postgres full-text +
pgvector, merged with Reciprocal Rank Fusion) -> cross-encoder rerank -> grounded answer
with `[listing_id]` citations -> code validation of citations and numbers.

## Layout

- `src/cyprus_rag/` application code, `tests/` pytest, `data/` datasets,
  `evals/` golden set and results (`evals/results/`), `docs/` spec, analysis

## Rules for this project

- Do filtering and arithmetic in SQL/code, never in the prompt.
- Validate all LLM output (Pydantic); verify citations in code, do not trust the model.
- Answer only from retrieved listings; if nothing matches, say so. Refuse legal and
  investment advice.
- Never commit secrets: `.env` stays ignored, only `.env.example` is committed.
- Keep evals honest: write the golden set before tuning, tune on dev, look at held-out last.
- Change one variable at a time in experiments.

## Progress

- [x] Step 1: project skeleton, docker postgres with pgvector
- [x] Step 2: listing schema and spec
- [x] Step 3: synthetic dataset
- [x] Step 4: postgres schema and idempotent ingestion
- [x] Step 5: embeddings with pgvector
- [x] Step 6: keyword search
- [x] Step 7: vector search with filters
- [x] Step 8: hybrid search with RRF
- [x] Step 9: LLM query parsing into filters
- [x] Step 10: reranking
- [x] Step 11: answers with citations
- [x] Step 12: wrap it in an API
- [x] Step 13: golden evaluation set
- [x] Step 14: retrieval metrics
- [x] Step 15: answer-quality evals
- [x] Step 16: experiments (ablations)
- [x] Step 17: failure analysis
- [x] Step 18: regression tests in CI
- [ ] Step 19: write it up (next)
