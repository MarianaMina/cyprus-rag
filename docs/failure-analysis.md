# Failure analysis (dev questions)

Where the assistant goes wrong, with evidence. Everything here uses the **dev** questions only;
the held-out questions have not been looked at. Reproduce the retrieval table with
`uv run python evals/failure_analysis.py` (free: it reads saved parses and searches locally).
The full list is in `evals/results/failure_dev.md`.

## Retrieval: 16 of 54 answerable questions were not perfect

Setup: Claude's filters + hybrid search + reranker, top 10. "Not perfect" means capped
recall@10 below 1.0. Each question is sorted by a rule applied in code, in this order:

1. **Filter too strict**: a truly relevant listing does not pass the filters Claude wrote.
2. **Filter missing**: the golden rule has a hard condition that Claude's form lacks.
3. **Ranking miss**: the filters are fine, but wanted listings were not ranked into the top 10.

| Cause | Questions | Typical case |
|---|---|---|
| Ranking miss | 8 | "Vibe" words (luxury, cozy, modern, family-friendly) with a large pool: g042 "a prestigious home to impress guests" (209 relevant of 2000), g029 "a snug little home with character", g100 "ζεστό στούντιο για φοιτητή" |
| Filter missing | 6 | g053 "πολυτελής βίλα με θέα": "θέα" (view) was not turned into `sea_view`. g043 "stays cool in August" and g059 "konta sti thalassa" need implied features. g071 and g076 ("1 bed", "2 bed"): see the note below. |
| Filter too strict | 2 | g038 "house for a young family": the rule also accepts villas, but the form can only say one type. g002 Greek "μονοκατοικία" (detached house) was mapped too narrowly. |

**Biggest category: ranking misses on vibe words** (8 of 16, and the lowest scores).
The evidence is that the filters were right in these cases and the relevant listings were
in the pool, but they were not ranked high. The vibe is only a soft hint in the text, and
the pool is large, so there is a lot to sort. They are also the hardest to fix.

**Note on the "2 bed" cases.** The parser writes "2 bed" as *at least* 2 bedrooms (a
convention we chose), while the golden rule means *exactly* 2. Part of this pile is a
disagreement between the product choice and the test, not a retrieval error. Neither is
obviously right, and it should be decided on purpose rather than tuned away.

## Fix attempt: either/or types and "a view" (dev, hybrid+rerank)

Two small parser changes, each re-parsed on all 62 dev questions (about $0.63 per round):

1. The form can say "house OR villa" (`types_any`), and the prompt line "a view means sea_view".
2. Same, but with "house" no longer read as "house or villa".

| | P@5 | capped recall@10 | MRR |
|---|---|---|---|
| before | 0.822 | 0.836 | 0.910 |
| try 1: "house" means house or villa | 0.81 | 0.82 | 0.88 |
| try 2: either/or only when the person says it | 0.83 | 0.84 | 0.90 |

- **Try 1 helped 4 questions and hurt 5.** It fixed g002 and g038 (the rule accepts house or
  villa), but five questions that say "house" (g018, g051, g073, g077, g099) expect a house
  only, so villas took their top-10 slots. The golden set uses "house" in both senses. That is a
  product decision, not something to tune away, so try 1 was dropped.
- **Try 2 kept what worked.** g053 "πολυτελής βίλα με θέα" went from 0.40 to 0.90 capped
  recall, because the view line now adds `sea_view`. Other changes are small (g042 0.2 to 0.1,
  g076 0.5 to 0.2, g077 0.9 to 0.8). g042 and g076 do not use either/or or a view, so these
  drops are probably re-parse noise (Claude words the search text a little differently each
  time), not caused by the new rules. I did not prove this for g077.
- **Net: about +0.01 on every measure, which is within noise for 54 questions.** The one clear,
  explained gain is g053.
- Before and after tables are kept in `evals/results/retrieval_dev_parsed_filters_before.md`,
  `..._try1.md` and the current `retrieval_dev_parsed_filters.md`.

**Still not done:** implied features ("stays cool" = air conditioning, "konta sti thalassa" =
near_beach: the prompt deliberately keeps "near the sea" vague), the "2 bed" clash, and the
vibe ranking, which is the biggest pile.

## Answers: what the layers found

- Layer 1 (code check of citations and numbers): 62 of 62 passed, after two false alarms
  were fixed (a capital "Listing_881" read as a number, and a count like "All 5 are...").
- Layer 2 (judge): grounded 61 of 62, answers the question 61 of 62.
- Human check of 30 answers: the judge agreed on 29 of 30 (97%, kappa 0.65). The one real
  error was an unsupported claim: the answer said all four other listings have a "quiet"
  setting, but one of them does not. The judge caught it.

## Questions the form cannot express

- **"Not in our data"**: Kolonaki (Athens) and "office space" were not caught, because the
  form has no way to say "this place or type is not in the data". The no-answer score was
  6 of 8 on dev.
- **Either/or** conditions (see above).
- **Unrecorded wishes** (stairs, lifts, pets): the assistant should say it cannot confirm
  them; this is handled in the answer prompt, not in the filters.

## Limits of this analysis

- 54 answerable questions: one question moves P@5 by about 0.02, so small gaps are noise.
- The listings are synthetic and the same AI family wrote the listings, most questions and
  the prompts. The judge is also the same family. Scores are optimistic.
- The "vibe" relevance comes from hidden labels in the synthetic data, so a ranking miss on a
  vibe is partly a question of how well the description text carries that vibe.
