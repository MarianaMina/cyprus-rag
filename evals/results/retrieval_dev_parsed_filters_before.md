# Retrieval, parsed filters (dev, 54 questions with an answer)

| mode | P@5 | recall@10 | capped recall@10 | MRR |
| --- | --- | --- | --- | --- |
| keyword | 0.76 | 0.24 | 0.75 | 0.88 |
| vector | 0.81 | 0.28 | 0.81 | 0.90 |
| hybrid | 0.81 | 0.29 | 0.83 | 0.91 |
| hybrid+rerank | 0.82 | 0.30 | 0.84 | 0.91 |

## Capped recall@10 by category

| category | questions | keyword | vector | hybrid | hybrid+rerank |
| --- | --- | --- | --- | --- | --- |
| filters | 11 | 0.96 | 1.00 | 0.97 | 1.00 |
| greek | 14 | 0.46 | 0.74 | 0.76 | 0.81 |
| multi | 9 | 0.69 | 0.78 | 0.77 | 0.83 |
| semantic | 12 | 0.82 | 0.72 | 0.78 | 0.73 |
| typos | 8 | 0.90 | 0.82 | 0.92 | 0.82 |

No-answer questions where the filters left nothing: 6 of 8.
Questions where the parser asked for a budget: 3 (scored as if searched).
