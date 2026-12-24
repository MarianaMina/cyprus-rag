# Retrieval, parsed filters (dev, 54 questions with an answer)

| mode | P@5 | recall@10 | capped recall@10 | MRR |
| --- | --- | --- | --- | --- |
| keyword | 0.77 | 0.25 | 0.75 | 0.87 |
| vector | 0.81 | 0.28 | 0.81 | 0.90 |
| hybrid | 0.82 | 0.29 | 0.83 | 0.91 |
| hybrid+rerank | 0.83 | 0.29 | 0.84 | 0.90 |

## Capped recall@10 by category

| category | questions | keyword | vector | hybrid | hybrid+rerank |
| --- | --- | --- | --- | --- | --- |
| filters | 11 | 0.96 | 1.00 | 0.98 | 1.00 |
| greek | 14 | 0.46 | 0.78 | 0.77 | 0.84 |
| multi | 9 | 0.68 | 0.74 | 0.72 | 0.79 |
| semantic | 12 | 0.78 | 0.74 | 0.77 | 0.72 |
| typos | 8 | 0.97 | 0.82 | 0.96 | 0.82 |

No-answer questions where the filters left nothing: 6 of 8.
Questions where the parser asked for a budget: 3 (scored as if searched).
