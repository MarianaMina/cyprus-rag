# Cyprus Real Estate RAG Assistant

Property search assistant for Cyprus that answers natural-language questions with cited
listings, and measures how good it is. Work in progress.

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
