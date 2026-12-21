"""Step 10, piece 1: what does a cross-encoder reranker do? A few hand-made sentences.

A higher score means "this text answers the question better". The first run downloads the model.

Run: uv run python notebooks/07_reranker_experiment.py
"""

import time

from sentence_transformers import CrossEncoder

MODEL_NAMES = [
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",  # small, about 0.5 GB
    "BAAI/bge-reranker-v2-m3",  # bigger, about 2 GB, covers more languages
]

LISTINGS = [
    "Apartment a short walk from the beach, with balcony.",
    "Villa with a large private swimming pool and garden.",
    "Villa with a mature garden. There is no pool.",
    "Office space in the city centre next to the bus station.",
    "Διαμέρισμα κοντά στην παραλία με μπαλκόνι.",
]

QUESTIONS = ["seaside flat", "villa without a pool", "διαμέρισμα δίπλα στη θάλασσα"]


def main() -> None:
    for name in MODEL_NAMES:
        print(f"\n=== {name} ===")
        model = CrossEncoder(name)
        model.predict([("warm up", "warm up")])  # the first call is slower, keep it out of timings
        for question in QUESTIONS:
            start = time.perf_counter()
            scores = model.predict([(question, text) for text in LISTINGS])
            ms = (time.perf_counter() - start) * 1000
            print(f"\n{question}   ({ms:.0f} ms for {len(LISTINGS)} texts)")
            for score, text in sorted(zip(scores, LISTINGS), reverse=True):
                print(f"  {score:7.3f}  {text}")
        # a realistic batch: the search will hand the reranker 30 candidates
        start = time.perf_counter()
        model.predict([("seaside flat", text) for text in LISTINGS * 6])
        print(f"\n30 texts: {(time.perf_counter() - start) * 1000:.0f} ms")


if __name__ == "__main__":
    main()
