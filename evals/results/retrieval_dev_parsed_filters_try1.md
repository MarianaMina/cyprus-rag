# Retrieval, parsed filters (dev, 54 questions with an answer)

| mode | P@5 | recall@10 | capped recall@10 | MRR |
| --- | --- | --- | --- | --- |
| keyword | 0.71 | 0.22 | 0.71 | 0.82 |
| vector | 0.78 | 0.27 | 0.80 | 0.89 |
| hybrid | 0.81 | 0.27 | 0.80 | 0.90 |
| hybrid+rerank | 0.81 | 0.27 | 0.82 | 0.88 |

## Capped recall@10 by category

| category | questions | keyword | vector | hybrid | hybrid+rerank |
| --- | --- | --- | --- | --- | --- |
| filters | 11 | 0.96 | 0.95 | 0.95 | 0.98 |
| greek | 14 | 0.33 | 0.73 | 0.71 | 0.81 |
| multi | 9 | 0.71 | 0.78 | 0.73 | 0.80 |
| semantic | 12 | 0.78 | 0.74 | 0.77 | 0.74 |
| typos | 8 | 0.93 | 0.80 | 0.92 | 0.76 |

No-answer questions where the filters left nothing: 6 of 8.
Questions where the parser asked for a budget: 3 (scored as if searched).
