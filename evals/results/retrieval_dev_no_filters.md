# Retrieval baseline, no filters (dev, 54 questions with an answer)

| mode | P@5 | recall@10 | capped recall@10 | MRR |
| --- | --- | --- | --- | --- |
| keyword | 0.40 | 0.11 | 0.40 | 0.50 |
| vector | 0.46 | 0.11 | 0.45 | 0.61 |
| hybrid | 0.48 | 0.12 | 0.47 | 0.66 |
| hybrid+rerank | 0.57 | 0.14 | 0.55 | 0.72 |

## Capped recall@10 by category

| category | questions | keyword | vector | hybrid | hybrid+rerank |
| --- | --- | --- | --- | --- | --- |
| filters | 11 | 0.72 | 0.68 | 0.69 | 0.74 |
| greek | 14 | 0.22 | 0.28 | 0.21 | 0.37 |
| multi | 9 | 0.44 | 0.41 | 0.43 | 0.49 |
| semantic | 12 | 0.40 | 0.47 | 0.57 | 0.57 |
| typos | 8 | 0.20 | 0.47 | 0.48 | 0.63 |
