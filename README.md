# Cyprus Real Estate RAG Assistant

Ask a question about property in Cyprus, in English or Greek, and get an answer that cites
real listings. The project also **measures how good it is**: retrieval scores, answer
checks, ablations and a failure analysis, all on a hand-checked question set.

> "3-bed villa in Paphos under 450k with a pool"
> "Σπίτι με κήπο στη Λευκωσία κάτω από 300 χιλιάδες"
> "cosy townhouse with a garden under 350k"

It is a learning and portfolio project. All listings are **synthetic** (see
[About the data](#about-the-data-it-is-synthetic) and [Honest limits](#honest-limits)).

## How it works

```mermaid
flowchart LR
    Q[question] --> P[1. parse with Claude<br/>filters + search text]
    P -->|too vague| C[ask a clarifying question]
    P --> F[2. SQL filters<br/>district, price, bedrooms, type, features]
    F --> K[keyword search<br/>Postgres full-text]
    F --> V[vector search<br/>pgvector, multilingual-e5]
    K --> H[3. merge with<br/>Reciprocal Rank Fusion]
    V --> H
    H --> R[4. rerank<br/>cross-encoder]
    R --> G[5. write answer with Claude<br/>cite listing ids]
    G --> X[6. check in code<br/>ids exist, numbers match]
    X --> A[answer + cited listings + warnings]
```

1. **Parse.** Claude turns the question into a validated form (Pydantic): hard filters
   plus the text to search for. If a key detail is missing (like a budget), it asks back
   instead of guessing.
2. **Filter in SQL.** Price, district, bedrooms and so on are applied by the database, never
   by the model.
3. **Hybrid retrieval.** Keyword and vector search each find 30 candidates, merged with
   Reciprocal Rank Fusion.
4. **Rerank.** A local cross-encoder reorders the candidates and the top ones go forward.
5. **Answer.** Claude writes an answer from those listings only, citing `[listing_id]`.
6. **Validate.** Code checks that every cited id exists and every number appears in the
   listings. Problems come back as `warnings`; the answer is never trusted blindly.

Rules the project keeps: filtering and arithmetic happen in code, all model output is
validated, and the assistant refuses legal and investment advice.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/), and (only for the full assistant) an
Anthropic account. The first run downloads two small local models (about 1 GB).

```bash
git clone https://github.com/MarianaMina/cyprus-rag.git
cd cyprus-rag
uv sync                                   # install dependencies
cp .env.example .env                      # the defaults work with the Docker database
docker compose up -d                      # Postgres with pgvector
uv run python -m cyprus_rag.ingest        # load the 2,000 synthetic listings
uv run python -m cyprus_rag.embed         # embed them (a few minutes on CPU)
uv run pytest -q                          # 111 tests, no API key needed
uv run python evals/ci_check.py           # free retrieval check, no API key needed
```

To ask questions, give the code a Claude credential: run `ant auth login`, or put
`ANTHROPIC_API_KEY` in `.env` (never commit `.env`). Then:

```bash
uv run uvicorn cyprus_rag.api:app
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
     -d '{"question": "3-bed villa in Paphos under 450k with a pool"}'
```

Each `/ask` call makes two Claude calls (parse and answer). Searching, filtering and
reranking run locally and cost nothing. `GET /health` checks the database.

Continuous integration (GitHub Actions) runs the tests and the free retrieval check on
every push, and fails if the scores drop below set floors.

## Results

All numbers are on the **62 dev questions** (54 with an answer, 8 where the right reply is
"nothing matches"). 42 more questions are held out and were **never run**, so every score
below was measured on questions I also tuned on. Read them as optimistic.
Everything is reproducible: `evals/results/` holds the raw numbers and `evals/` the scripts.

**How to read the measures** (top 10 results per question):
- **P@5**: of the first 5 results, the share that are correct listings.
- **Capped recall@10**: of the correct listings that could fit in 10 places, the share found.
  (Plain recall would be tiny when a question has hundreds of correct listings.)
- **MRR**: 1 divided by the rank of the first correct listing, averaged. 1.0 means the best result is always first.
- **Noise:** with 54 questions, one question moves P@5 by about 0.02. Gaps smaller than that mean nothing.

### 1. Filters matter most

| search | no filters: P@5 | capped recall@10 | MRR | Claude's filters: P@5 | capped recall@10 | MRR |
|---|---|---|---|---|---|---|
| keyword | 0.40 | 0.40 | 0.50 | 0.77 | 0.75 | 0.87 |
| vector | 0.46 | 0.45 | 0.61 | 0.81 | 0.81 | 0.90 |
| hybrid (RRF) | 0.48 | 0.47 | 0.66 | 0.82 | 0.83 | 0.91 |
| hybrid + rerank | 0.57 | 0.55 | 0.72 | 0.83 | 0.84 | 0.90 |

- Turning the question into hard SQL filters lifts every search method by 0.26 to 0.37 P@5.
  This is the biggest effect in the project.
- Hybrid beats keyword or vector alone, but not by much once filters are on.
- The reranker helps a lot without filters (+0.09 P@5) and almost nothing with them (+0.01),
  because the filters already removed most wrong listings.

### 2. Other experiments (one change each, run before the fix in section 3)

| experiment | result | verdict |
|---|---|---|
| Embed the description only vs description + listing facts | P@5 0.822 vs 0.837 (hybrid + rerank) | within noise; kept the description only |
| Filters on vs off (section 1) | P@5 0.822 vs 0.570 | filters win clearly |

### 3. Failure analysis and a measured fix

16 of the 54 questions were not perfect. The biggest group (8) is **vibe words** such as
"luxury", "cozy" and "family-friendly": the filters are right but many listings qualify, and the
text carries the vibe only softly. Six more had a condition the form could not express
(for example "με θέα", "a view") and 2 were filtered too strictly.

I tried two parser changes and re-ran everything after each:

| | P@5 | capped recall@10 | MRR |
|---|---|---|---|
| before | 0.822 | 0.836 | 0.910 |
| try 1: "house" also means villa | 0.81 | 0.82 | 0.88 |
| try 2 (kept): either/or only when the person says it, "a view" means sea view | 0.83 | 0.84 | 0.90 |

Try 1 fixed 2 questions and **broke 5**, because the question set uses "house" in both senses.
I dropped it. Try 2 clearly fixed one question (a Greek "villa with a view": 0.40 to 0.90) and
left the rest within noise. Details and the full list: [docs/failure-analysis.md](docs/failure-analysis.md).

### 4. By question type (hybrid + rerank, capped recall@10)

| type | questions | score |
|---|---|---|
| filters (clear conditions) | 11 | 1.00 |
| Greek | 14 | 0.84 |
| several conditions | 9 | 0.79 |
| typos | 8 | 0.82 |
| semantic ("vibe") | 12 | 0.72 |

The reranker did **not** help everywhere: on typo questions hybrid alone scored 0.96 and
hybrid + rerank 0.82, and on semantic questions 0.77 and 0.72. I did not investigate why.
For the 8 no-answer questions, the filters left nothing in 6.

### 5. Are the answers any good?

| check | result |
|---|---|
| Code check: every cited id exists, every number appears in the listings | 62 of 62 passed |
| Claude as judge: answer is grounded in the listings | 61 of 62 |
| Claude as judge: answer addresses the question | 61 of 62 |
| Judge vs my own labels on 30 answers | agreed on 29 of 30 (kappa 0.65) |

The judge is the same model family that wrote the answers, so I checked it against my own
marks on 30 answers instead of trusting it. It also caught the one real error I found: a
claim that four listings were "quiet" when one was not.

## What failed, and what I would do next

**What did not work**
- **"House" also means villa (try 1).** It fixed 2 questions and broke 5. The question set uses
  "house" in both senses, so no prompt can satisfy both. This is a product decision, so I kept
  the narrow reading rather than tuning to the test.
- **Vibe words** ("luxury", "cozy", "family-friendly") are the biggest failure group (8 of 16).
  The filters are right, but many listings qualify and the text only hints at the vibe. I did
  not fix this.
- **The reranker is not a free win.** It helped without filters and barely with them, and it
  scored lower than hybrid alone on typo and vibe questions.
- **"Not in our data."** The form cannot say "this place or type does not exist here", so
  questions about Kolonaki (Athens) or office space were not caught. Filters left nothing for
  6 of 8 no-answer questions.
- **"2 bed"** is read as "at least 2" in the code and "exactly 2" in some test questions.

**What I would do next**
1. Run the 42 held-out questions once, report the result and change nothing afterwards.
2. Decide the "house" and "2 bed" conventions on purpose, then fix the test or the parser.
3. Try to improve vibe ranking: richer text to embed, or an LLM reranker, measured one change at a time.
4. Let the parser say "not in our data" and answer that plainly.
5. Add a second judge from a different model family, and more questions written by people.

## Honest limits

- **The data is synthetic.** Listings come from templates, so the text is more uniform than real
  listings, and prices are illustrative. Real data would score lower. This shows how the system
  is built and measured, not how it would perform in the market.
- **The same AI family built and graded most of it.** Claude wrote 96 of the 104 questions (I
  wrote 8), the prompts, and the answers, and it also acts as the judge. That can flatter the scores.
  I checked the judge against my own labels on 30 answers: 29 of 30 agreed, with kappa 0.65,
  which is decent but not strong, on a small sample.
- **Small scale.** 2,000 listings, 54 answerable dev questions. One question moves P@5 by about
  0.02, so small differences are noise.
- **Scores are optimistic.** I tuned the parser prompt and the form on the dev questions, and the
  CI floors come from the same data. The held-out set was not run. While searching the question file
  I accidentally printed 4 held-out questions; nothing was tuned on them.
- **Narrow scope.** Sales only, Cyprus only, English and Greek only. Cost and speed were not
  benchmarked at scale. Each `/ask` call makes two Claude calls, and the parse step cost about
  $0.01 per question in the evals.
- **CI guards the search code, not the prompt.** CI uses Claude's saved replies, so it cannot
  judge a new prompt. That needs the paid eval, and CI says so when the prompt changes.

## About the data: it is synthetic

All listings are **synthetic**. They are not real properties, real prices or real people.

- Structured fields (district, price, bedrooms, features) are generated with seeded
  randomness around approximate, rounded price levels per district.
  The price levels are illustrative, not official statistics.
- Descriptions are written from templates in six styles (short, long, agent-speak, messy
  with typos, Greek, mixed Greek and English). No LLM is used to generate them, so the
  text is more uniform than real listings. Treat results as optimistic.
- Each listing keeps hidden ground truth (`truth`): which features are true, which the
  text actually mentions, and which "vibes" it expresses. This is used for evals only.

Regenerate: `uv run python -m cyprus_rag.generate --n 2000 --seed 42` (writes `data/listings.jsonl`).

See `docs/spec.md` for scope (sales only) and `PLAN_real_estate_rag.md` for the plan.
