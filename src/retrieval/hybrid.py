from collections import Counter
from functools import lru_cache
from .bm25 import BM25
from .dataset import DATA, read
from .tokenizer import tokens, Aliases, language
from .vector_store import Cosine, Dense


def rank(scores, k):
    return sorted(scores, key=lambda i: (-scores[i], i))[:k]


def fuse(*lists):
    result = Counter()
    for ids in lists:
        for i, key in enumerate(ids, 1):
            result[key] += 1/(60+i)
    return result


@lru_cache(maxsize=32000)
def tokenize(text):
    return tokens(text)


class Retriever:
    def __init__(self, corpus="geo", encoder="concept", aliases=True):
        if corpus not in ("geo", "xquad") or encoder not in ("concept", "e5"):
            raise ValueError("invalid corpus or encoder")
        self.docs = read(DATA / f"corpus/{corpus}.jsonl")
        self.alias = Aliases(read(DATA / "corpus/aliases.jsonl") if corpus == "geo" and aliases else [])
        self.encoder = encoder
        self.dense = Dense() if encoder == "e5" else None
        self.base = {}

    def index(self, docs, lang):
        key = lang or "all"
        if docs is self.docs and key in self.base:
            return self.base[key]
        visible = {d["id"]: d for d in docs if not lang or d["language"] == lang}
        terms = {i: tokenize(d["text"]) for i, d in visible.items()}
        bundle = visible, BM25(terms), None if lang or self.dense else Cosine(terms)
        if docs is self.docs:
            self.base[key] = bundle
        return bundle

    def search(self, question, mode="M2", k=5, docs=None):
        if mode == "M0":
            return []
        if mode not in ("M1", "M2") or k < 1:
            raise ValueError("invalid retrieval parameters")
        visible, bm, cosine = self.index(self.docs if docs is None else docs,
                                         language(question) if mode == "M1" else None)
        if not visible:
            return []
        terms = tokens(question)
        if mode == "M1":
            scores = bm.scores(terms)
        else:
            expanded = self.alias.expand(terms)
            lexical = bm.scores(expanded)
            semantic = (self.dense.scores(question, {i:d["text"] for i,d in visible.items()})
                        if self.dense else cosine.scores(expanded))
            depth = max(k, 50)
            scores = fuse(rank(lexical, depth), rank(semantic, depth))
        return [dict(visible[i], score=scores[i]) for i in rank(scores, k)]
