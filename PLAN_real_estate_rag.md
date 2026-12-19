# Project 1: Cyprus Real Estate RAG Assistant

**Goal:** Build a property search assistant that answers natural-language questions ("3-bed near Limassol marina under 400k with a garden") with answers that cite real listings, and **measure how good it is**.

**Why this project:** It shows employers you can build, evaluate and ship a retrieval-augmented system, not just call an API.

**Time estimate:** 4-6 weeks, about 1-2 hours per day.

---

## 0. How we work (the "learn first, commit second" rule)

This plan is built for learning, not speed. Every step has the same 5 parts:

1. **Like you're 5**: a simple story for the idea.
2. **What you build**: the concrete deliverable.
3. **How**: the practical steps.
4. **Checkpoint**: questions you must answer *in your own words* before moving on.
5. **Commit**: only after the checkpoint.

### The commit gate
Before every `git commit`, whoever is helping you (Claude Code, Claude chat, a friend) must:

- [ ] Explain what the code does and **why** it was written that way.
- [ ] Ask you the checkpoint questions and wait for your answers.
- [ ] Ask: "Do you want to commit this now? Anything you'd change?"
- [ ] Only then run `git commit`.

If you can't answer a checkpoint question, **do not commit**. Ask for another explanation, an analogy, or a smaller experiment. Understanding is the product here.

> **Tip for Claude Code:** put this rule in a `CLAUDE.md` file at the repo root: "Never run git commit without explaining the change, asking me the checkpoint questions, and getting my explicit yes." You can enforce it with a hook that blocks `git commit` until you confirm, which you already know how to do from MarketPulse.

### Keep a learning log
Create `docs/learning-log.md`. After each step, write 3-5 sentences in your own words: what I built, what confused me, what I'd tell a friend. This becomes your blog material and interview talking points.

---

## Tech choices (change them if you like, but know why)

| Piece | Choice | Why |
|---|---|---|
| Language / API | Python, FastAPI | You already know them well |
| Database | PostgreSQL + `pgvector` (Docker) | Keyword search, filters and vector search in one place |
| Embeddings | A multilingual model (e.g. `multilingual-e5` or `bge-m3` via `sentence-transformers`, or a hosted embedding API) | Greek and English listings |
| Reranker | A cross-encoder reranker (e.g. `bge-reranker`) or a hosted rerank API | Better ordering of top results |
| LLM | Claude API | Answer generation and LLM-as-judge |
| Tests | pytest | You already do this well |
| Data | **Synthetic listings** seeded with real public statistics | Legal, and you know the ground truth for evals |

Check current model names and pricing before choosing; they change often.

---

## Step 1: Set up the project

**Like you're 5:** Before building a treehouse, you pick a tree, gather tools, and put them in one toolbox so nothing gets lost.

**What you build:** A clean repo with a working Python environment, a Postgres database running in Docker, and one passing test.

**How:**
1. Create the repo and folders: `src/`, `tests/`, `data/`, `evals/`, `docs/`.
2. Set up the environment (`uv` or `venv`) and dependencies.
3. Write `docker-compose.yml` with Postgres and the `pgvector` extension.
4. Add `.env.example`, `.gitignore` (never commit API keys) and `CLAUDE.md` with the commit gate.
5. Write one trivial test that connects to the database.

**Checkpoint:**
- What is Docker, and why use it instead of installing Postgres directly?
- Why must `.env` never be committed?
- What does `pgvector` add to Postgres?

**Commit:** `chore: project skeleton, docker postgres with pgvector`

---

## Step 2: Define the problem and the data shape

**Like you're 5:** Before sorting toys, you decide what a toy card looks like: name, color, size. Every toy gets the same card so you can find things.

**What you build:** A `Listing` schema and a short written spec of what the assistant should and shouldn't do.

**How:**
1. Define fields with Pydantic: id, title, description (English or Greek), type, district, area, price, bedrooms, bathrooms, size_m2, features (pool, garden, sea view...), listing_date.
2. Write `docs/spec.md`: 10 example user questions, what a good answer looks like, and what the assistant must refuse (e.g. legal or investment advice, listings it doesn't have).
3. Decide which parts are **structured filters** (price, bedrooms) and which are **semantic** ("quiet, family-friendly feel").

**Checkpoint:**
- Why is it better to filter `price < 400000` with SQL than to ask the AI to do it?
- Give one question that needs a filter and one that needs meaning-based search.
- What should the assistant say when no listing matches?

**Commit:** `feat: listing schema and project spec`

---

## Step 3: Create the synthetic dataset

**Like you're 5:** We don't have a real toy shop, so we draw 2,000 pretend toys. Because we drew them, we know exactly which ones are red, so we can check later whether the helper finds the red ones.

**What you build:** A generator that produces 1,000-3,000 realistic listings.

**How:**
1. Use real public statistics (e.g. district price ranges) to make prices and areas plausible.
2. Generate structured fields programmatically with controlled randomness.
3. Use an LLM to write the free-text description from the structured fields, in varied styles: short, long, agent-speak, messy, mixed Greek and English, with typos.
4. Store which hidden facts each listing contains (e.g. `has_garden: true`). These become your evaluation ground truth later.
5. Add a data-quality test: no missing fields, prices in range, no duplicate ids.
6. State in the README that the data is synthetic.

**Checkpoint:**
- Why does synthetic data make evaluation easier?
- What is one way synthetic data could mislead you? (Hint: it's too clean or too uniform.)
- How did you make descriptions varied enough to be realistic?

**Commit:** `feat: synthetic listing generator and dataset`

---

## Step 4: Load data into Postgres

**Like you're 5:** We put all the toy cards into a big filing cabinet with labeled drawers.

**What you build:** A `listings` table, plus an ingestion script that is safe to run twice.

**How:**
1. Create the table with proper types and indexes (district, price, bedrooms).
2. Write an idempotent ingestion script (running it twice doesn't duplicate rows).
3. Test with a few SQL queries, and use `EXPLAIN` to see whether your index is used.

**Checkpoint:**
- What does idempotent mean, and why does it matter for pipelines?
- What did `EXPLAIN` tell you about your index?

**Commit:** `feat: postgres schema and idempotent ingestion`

---

## Step 5: Understand and create embeddings

**Like you're 5:** Imagine every sentence becomes a dot on a giant map. Sentences with similar meanings land close together, so "cozy flat by the sea" lands near "small apartment near the beach", even though the words differ. The list of numbers that says where the dot goes is called an **embedding**.

**What you build:** An embedding step that turns every listing into a vector stored in `pgvector`.

**How:**
1. First, **experiment in a notebook**: embed 10 sentences and print the similarity between pairs. Include one Greek and one English sentence with the same meaning.
2. Decide what text to embed per listing (description only? description plus key facts?).
3. Add a `vector` column and an index (try both exact search and an approximate one such as HNSW, and compare).
4. Batch the embedding calls, log time and cost, and cache results so you don't pay twice.

**Checkpoint:**
- In one sentence, what is an embedding?
- Why can embeddings match "beach" with "seaside" but plain keyword search can't?
- What does cosine similarity measure?
- What is the tradeoff between exact and approximate (HNSW) search?

**Commit:** `feat: embeddings pipeline with pgvector index`

---

## Step 6: Keyword search (the old-school baseline)

**Like you're 5:** This is like looking in the back of a book's index: find the exact word, jump to the page. Fast and precise, but it doesn't understand meaning.

**What you build:** Full-text search over listings with Postgres.

**How:**
1. Add a `tsvector` column and a GIN index.
2. Write a `keyword_search(query, k)` function.
3. Try queries where it works ("Paphos villa pool") and fails ("somewhere calm for retirees").

**Checkpoint:**
- When does keyword search beat vector search? (Hint: exact names, codes, numbers.)
- Give one query where keyword search fails completely.

**Commit:** `feat: postgres full-text keyword search`

---

## Step 7: Vector search

**Like you're 5:** Now we ask the map: "Which dots are nearest to my question?"

**What you build:** `vector_search(query, k, filters)`: embed the query, find the nearest listings, and apply SQL filters at the same time.

**How:**
1. Embed the user query with the **same model** used for the listings.
2. Query `pgvector` for the nearest neighbors, with optional filters (price, district, bedrooms).
3. Compare its results to keyword search on 10 queries by eye. Write down what you notice.

**Checkpoint:**
- Why must the query and the documents use the same embedding model?
- What happens if you filter *after* retrieving the top k instead of before?
- Where did vector search beat keyword search, and where did it lose?

**Commit:** `feat: vector search with metadata filters`

---

## Step 8: Hybrid search

**Like you're 5:** Two friends help you look for a toy. One reads the labels exactly, the other understands what you mean. You ask both, then combine their answers into one best list.

**What you build:** Hybrid retrieval that merges keyword and vector results with **Reciprocal Rank Fusion (RRF)**.

**How:**
1. Run both searches, take the top 30 from each.
2. Merge with RRF: each result's score is the sum of `1 / (60 + rank)` across lists.
3. Compare keyword-only, vector-only and hybrid on the same queries.

**Checkpoint:**
- Why combine ranks instead of raw scores?
- On which queries did hybrid win? Did it ever lose?

**Commit:** `feat: hybrid retrieval with reciprocal rank fusion`

---

## Step 9: Query understanding (filters from natural language)

**Like you're 5:** When you say "a cheap flat in Limassol", someone has to translate "cheap" and "Limassol" into rules the filing cabinet understands.

**What you build:** An LLM step that turns a question into structured filters plus a semantic query, using a validated schema.

**How:**
1. Ask Claude to output JSON: `{district, max_price, min_bedrooms, features, semantic_query}`.
2. Validate with Pydantic; reject or retry on malformed output.
3. Handle vague words ("cheap", "near the sea") explicitly: ask a clarifying question, or use documented defaults.
4. Unit-test with 20 example questions.

**Checkpoint:**
- Why validate LLM output instead of trusting it?
- What should happen when the user says "cheap" but gives no number?

**Commit:** `feat: LLM query parsing into validated filters`

---

## Step 10: Reranking

**Like you're 5:** The first helpers grab 30 toys quickly. Then a careful grown-up looks at each one next to your question and puts the best at the top. Slower, but much smarter.

**What you build:** A reranking step that reorders the top 30 hybrid results and keeps the best 5-8.

**How:**
1. Add a cross-encoder reranker (local model or hosted API).
2. Measure the latency it adds.
3. Compare with and without it on your queries.

**Checkpoint:**
- Why not use the reranker on *all* listings? (Hint: cost and speed.)
- What did reranking change, and was it worth the latency?

**Commit:** `feat: cross-encoder reranking stage`

---

## Step 11: Generate answers with citations

**Like you're 5:** The helper now reads only the few toy cards that were found, then tells you the answer and points at the cards it used. If no card matches, it must say "I didn't find one" instead of making things up.

**What you build:** The "G" in RAG: a prompt that answers **only** from retrieved listings and cites listing ids.

**How:**
1. Write a prompt with the retrieved listings in clearly delimited blocks.
2. Require citations like `[listing_1234]` for every claim.
3. Add a rule: if the context doesn't contain the answer, say so.
4. Post-check in code: every cited id must exist in the retrieved set; flag any number in the answer that isn't in the context. (Same idea as your MarketPulse hooks.)
5. Try to break it: ask about a listing that doesn't exist, ask for legal advice.

**Checkpoint:**
- What is a hallucination, and how do the citation rules reduce it?
- Why check citations in code instead of trusting the model?
- What did the assistant do when you tried to trick it?

**Commit:** `feat: grounded answer generation with citation validation`

---

## Step 12: Wrap it in an API

**Like you're 5:** We build a front door so other programs (and people) can knock and ask questions.

**What you build:** A FastAPI app with `POST /ask` and `GET /health`.

**How:**
1. Define request and response models (answer, cited listings, filters used, latency).
2. Add timeouts, error handling and basic logging.
3. Add integration tests with pytest (mock the LLM call).

**Checkpoint:**
- What belongs in the response besides the answer, and why? (Hint: debugging and trust.)
- What happens if the LLM API times out?

**Commit:** `feat: fastapi ask endpoint with tests`

---

## Step 13: Build the golden evaluation set

**Like you're 5:** Before a spelling test, the teacher writes the answer key. We write our answer key now, **before** we tune anything, so we can't cheat.

**What you build:** 100+ test questions, each with the listing ids that *should* be retrieved.

**How:**
1. Because the data is synthetic, derive the right answers from structured fields (e.g. "garden + Larnaca + under 300k" gives a computable set).
2. Mix question types: easy filters, semantic descriptions, Greek questions, typos, multi-constraint, and **no-answer** questions.
3. Store as JSONL in `evals/golden.jsonl`. Split into a dev set (tune on this) and a held-out set (look only at the end).

**Checkpoint:**
- Why keep a held-out set?
- Why include questions that have *no* correct listing?
- What bias might exist if the same LLM wrote both the data and the questions?

**Commit:** `feat: golden eval dataset with dev and held-out split`

---

## Step 14: Retrieval metrics

**Like you're 5:** We count how many right toys the helper found and how close to the top they were.

**What you build:** An eval script that reports **recall@k**, **precision@k** and **MRR** for each retrieval mode.

**How:**
1. Implement the metrics yourself with unit tests on tiny hand-made examples (to prove they're correct).
2. Run keyword-only, vector-only, hybrid, hybrid+rerank.
3. Output a results table and save it to `evals/results/`.

**Checkpoint:**
- Explain recall@5 and MRR to a friend.
- Which mode won, and by how much?
- Which question categories are weakest?

**Commit:** `feat: retrieval eval harness and baseline results`

---

## Step 15: Answer-quality evals (LLM as judge)

**Like you're 5:** A second helper reads the first helper's answer and checks: Is it true? Did it use the cards? Did it answer the question?

**What you build:** Automated scoring of final answers on **groundedness**, **correctness** and **refusal behavior**.

**How:**
1. Layer 1: deterministic checks (citations valid, numbers appear in context).
2. Layer 2: LLM-as-judge with a clear rubric and structured scores.
3. **Validate the judge**: hand-label 30 answers yourself and measure how often the judge agrees.
4. Save per-question results so you can inspect failures.

**Checkpoint:**
- What are the weaknesses of LLM judges? (Hint: bias, inconsistency.)
- How did you check that your judge can be trusted?

**Commit:** `feat: answer evals with deterministic checks and validated judge`

---

## Step 16: Experiments (ablations)

**Like you're 5:** We change one thing at a time (a different pair of glasses, a bigger magnifier) and measure whether the helper gets better. Only one change at a time, or we won't know what helped.

**What you build:** A table of experiments with numbers.

**Experiments to run (one variable each):**
- Chunking: embed description only vs description plus structured facts
- Embedding model A vs B (include Greek queries)
- Number of results passed to the LLM: 3 vs 5 vs 10
- Reranker on vs off
- Prompt version A vs B
- Smaller vs larger LLM (quality vs cost vs latency)

**Checkpoint:**
- Which single change helped most? Why do you think so?
- Did anything surprise you?

**Commit:** `feat: experiment runner and ablation results`

---

## Step 17: Failure analysis

**Like you're 5:** When the helper gets something wrong, we don't just say "oops": we look at *why* and sort the mistakes into piles.

**What you build:** `docs/failure-analysis.md`.

**How:**
1. Collect the 20 worst questions.
2. Categorize: retrieval miss, bad filter parsing, hallucination, over-refusal, language problems.
3. Fix the top one or two causes, re-run evals, and record before and after.

**Checkpoint:**
- What is the biggest failure category, and what's your evidence?
- Did your fix cause regressions elsewhere?

**Commit:** `docs: failure analysis and targeted fixes`

---

## Step 18: Regression tests in CI

**Like you're 5:** We put a guard at the door: if a new change makes the helper worse than before, the guard says "stop, not allowed."

**What you build:** GitHub Actions that run unit tests plus a small eval subset, and fail if key metrics drop below a threshold.

**How:**
1. Pick a small, cheap eval subset (about 20 questions).
2. Set thresholds from your current results (e.g. recall@5 must stay above X).
3. Cache embeddings and mock where possible to control cost.

**Checkpoint:**
- Why do evals belong in CI like unit tests?
- How did you pick the thresholds, and what's the risk of setting them too tight?

**Commit:** `ci: eval-based regression gate`

---

## Step 19: Write it up

**Like you're 5:** Show-and-tell! You explain what you built so others understand and trust it.

**What you build:** A README and one blog post.

**Include:**
- Architecture diagram (query, parse, hybrid retrieve, rerank, generate, validate)
- Results table (retrieval modes, ablations, before and after the fixes)
- What failed and what you'd do next
- Honest limits: synthetic data, judge bias, small scale
- A short demo GIF or video
- A "how to run" section that works from a clean clone

**Checkpoint:**
- Can a stranger run it in 10 minutes?
- Can you explain every number in your results table?

**Commit:** `docs: readme, architecture and results writeup`

---

## Definition of done

- [ ] Hybrid retrieval plus reranking working, with filters parsed from natural language
- [ ] Answers are grounded, cited and validated in code
- [ ] 100+ question golden set with retrieval and answer metrics
- [ ] At least 5 experiments with a results table
- [ ] Failure analysis with measured fixes
- [ ] CI gate on eval metrics
- [ ] README and one published write-up
- [ ] You can explain every component without notes

## Interview talking points you'll earn

- "I compared keyword, vector and hybrid retrieval and measured recall@k and MRR."
- "I validated my LLM judge against human labels, with X% agreement."
- "I moved filtering and arithmetic out of the prompt and into code."
- "Reranking improved MRR by X at the cost of Y ms."
- "I used synthetic data on purpose so my evals had exact ground truth."

## Next projects (after this one)

2. Add tracing, cost dashboards and tool-using agent behavior
3. Deploy publicly with a simple frontend
4. Fine-tuning vs prompting mini study
