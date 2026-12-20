"""Step 5 experiment: what does an embedding look like, and what is 'close'?

Run:  uv run python notebooks/01_embedding_experiment.py
"""

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL = "intfloat/multilingual-e5-small"
# E5 models expect a prefix: "query: " for questions, "passage: " for documents.
sentences = [
    "cozy flat by the sea",                      # 0
    "small apartment near the beach",            # 1  same meaning as 0
    "μικρό διαμέρισμα κοντά στην παραλία",       # 2  Greek, same meaning as 1
    "luxury villa with private pool",            # 3
    "spacious house with a large garden",        # 4
    "quiet street, peaceful neighbourhood",      # 5
    "noisy road next to a busy motorway",        # 6  opposite of 5
    "3-bedroom villa in Paphos with a pool",     # 7  related to 3
    "recipe for chocolate cake",                 # 8  unrelated
    "ακριβή βίλα με ιδιωτική πισίνα",            # 9  Greek, same meaning as 3
]

model = SentenceTransformer(MODEL)
vecs = model.encode([f"passage: {s}" for s in sentences], normalize_embeddings=True)
print(f"each sentence became {vecs.shape[1]} numbers; first 5 of sentence 0: {np.round(vecs[0][:5], 3)}\n")

# With unit-length vectors, cosine similarity is just the dot product.
sim = vecs @ vecs.T
pairs = [(0, 1), (1, 2), (3, 9), (3, 7), (5, 6), (0, 4), (0, 8), (3, 8)]
for i, j in pairs:
    print(f"{sim[i, j]:.3f}  {sentences[i]!r}  <->  {sentences[j]!r}")

# Does a keyword-free query find the right sentence?
q = model.encode(["query: somewhere calm to retire near the water"], normalize_embeddings=True)[0]
ranked = np.argsort(-(vecs @ q))[:3]
print("\nquery: 'somewhere calm to retire near the water' -> top 3:")
for r in ranked:
    print(f"  {vecs[r] @ q:.3f}  {sentences[r]!r}")
