# I built a property-search assistant, then tried to break it

*A RAG project where the measuring mattered more than the building.*

I wanted to learn how retrieval-augmented generation (RAG) really works, so I built an
assistant that answers questions about Cyprus property, in English or Greek, and cites the
listings it used. "3-bed villa in Paphos under 450k with a pool." "Σπίτι με κήπο στη Λευκωσία
κάτω από 300 χιλιάδες."

The assistant was the easy part. The interesting part was finding out whether it was any good,
and what to believe when the numbers said yes.

All the listings are synthetic, so nothing here says how it would do on the real market. It is
a project about method.

## The pipeline

A question goes through six steps:

1. **Parse.** Claude turns the question into a structured form: hard filters (district, price,
   bedrooms, type, features) plus the text to search for. If the budget is missing, it asks back.
2. **Filter in SQL.** The database applies the filters. The model never does arithmetic or
   comparisons.
3. **Hybrid search.** Postgres keyword search and pgvector similarity each find candidates, and
   Reciprocal Rank Fusion merges the two lists.
4. **Rerank.** A small local cross-encoder reorders the top candidates.
5. **Answer.** Claude writes a reply using only those listings, citing `[listing_id]`.
6. **Validate.** Code checks that every cited id exists and every number appears in the listings.

The rule I kept: *do not trust the model for anything code can check.*

## Measuring it

I wrote a question set before tuning anything: 104 questions in English, Greek, typos and mixed
language, split into 62 for development and 42 held out. For each one, the answer key says
which listings are right.

I scored the top 10 results with three measures. P@5 is the share of the first five results
that are correct. Capped recall is how many of the findable correct listings appeared. MRR
rewards putting a correct one first. With 54 answerable dev questions, one question moves P@5
by about 0.02, so anything smaller than that is noise.

### The biggest lever was boring

| | P@5, no filters | P@5, with Claude's filters |
|---|---|---|
| keyword | 0.40 | 0.77 |
| vector | 0.46 | 0.81 |
| hybrid | 0.48 | 0.82 |
| hybrid + rerank | 0.57 | 0.83 |

Turning the question into SQL filters gave a gain of 0.26 to 0.37 P@5 on every search method.
Nothing clever about embeddings came close: the one embedding change I tried (adding listing
facts to the embedded text) moved P@5 by 0.015, within noise. My explanation, which I did not
test separately, is that similarity search is good at "what is this about" and poor at hard
limits like "under 450k".

### The reranker was not a free win

Without filters, the reranker added 0.09 P@5. With filters, it added about 0.01, because the
filters had already removed most wrong listings. On typo questions and vibe questions it scored
*worse* than plain hybrid search. I did not find out why.

## Looking at failures

Of 54 answerable questions, 16 were not perfect. I sorted them with rules applied in code:
filter too strict, filter missing a condition, or good filters but poor ranking.

The biggest group, 8 of 16, was **vibe words**: "luxury", "cozy", "family-friendly". The filters
were right, but hundreds of listings qualified and the text only hints at the vibe, so the right
ones did not float to the top. That is a hard problem and I did not solve it.

## A fix that made things worse

One failure was "house for a young family", where the answer key accepted both houses and
villas, but my form could only say one type. So I told the parser that "house" means house or
villa.

It fixed 2 questions and broke 5. Other questions say "house" and mean a house only, and
villas pushed the right listings out of the top 10. The same word meant two things in my own
test set. That is not a bug to tune away, it is a product decision. I dropped the change,
added a narrower rule (either/or only when the person names two types), and re-ran everything.

The narrower rule fixed one question clearly (a Greek "villa with a view": 0.40 to 0.90 recall)
and left everything else within noise. The overall effect was about +0.01. The real lesson was
the process: **you only find regressions by re-running the whole set after every change.**
I turned that into a CI check that fails if scores drop below a floor.

## Can I trust the answers?

I used three layers. Code checks citations and numbers, and all 62 dev answers passed. Claude
acts as a judge on whether each answer is grounded and on point, and it passed 61 of 62. Then
I checked the judge against my own labels on 30 answers: we agreed on 29 (kappa 0.65). The one
real error it caught was a claim that four listings were "quiet" when one was not.

## What I would not claim

- **The data is synthetic**, from templates, so it is more uniform than real listings.
- **Claude wrote 96 of the 104 questions, and the prompts, and also judges.** Same-family
  grading tends to flatter the scores.
- **I tuned on the dev questions**, so those numbers are optimistic. The 42 held-out questions
  were never run.
- **The scale is small.** 2,000 listings, 54 answerable questions.
- CI protects the search code but cannot judge a new prompt without paying for a re-run.

## What I learned

1. Put filtering and arithmetic in code, and measure it. It was the biggest win.
2. Write the question set before you tune, and keep some of it unseen.
3. Look at the failures by hand. The category counts told me where to work.
4. Every "improvement" can break something. Re-run everything.
5. Say what your numbers do not show. A result with its limits stated is more useful than
   a bigger number without them.

Code, results and the full failure analysis are in the repository.
