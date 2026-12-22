# Experiment: filters (dev, 54 questions with an answer)

| variant | search | P@5 | capped recall@10 | MRR |
| --- | --- | --- | --- | --- |
| no filters (raw question) | hybrid | 0.481 | 0.466 | 0.663 |
| no filters (raw question) | hybrid+rerank | 0.570 | 0.549 | 0.725 |
| Claude's filters | hybrid | 0.815 | 0.836 | 0.913 |
| Claude's filters | hybrid+rerank | 0.822 | 0.836 | 0.910 |
