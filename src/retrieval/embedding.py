"""Offline bilingual domain features and optional learned multilingual embeddings."""
from collections import Counter
from math import sqrt
from functools import lru_cache
from .tokenizer import tokens

CONCEPTS = {w: concept for concept, words in {
    "district": "district জেলা জেলায় জেলার",
    "upazila": "upazila subdistrict উপজেলা উপজেলায় উপজেলার",
    "union": "union ইউনিয়ন ইউনিয়নটি",
    "within": "in located contains অন্তর্গত অবস্থিত"
}.items() for w in tokens(words)}


def vector(words, idf):
    counts = Counter(CONCEPTS.get(w, w) for w in words)
    for w in counts:
        counts[w] *= idf.get(w, 1) * (0.3 if w in CONCEPTS.values() else 1)
    norm = sqrt(sum(x*x for x in counts.values())) or 1
    return {w: x/norm for w, x in counts.items()}


@lru_cache(maxsize=1)
def e5():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
