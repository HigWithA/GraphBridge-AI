from pathlib import Path
from collections import Counter, defaultdict
from math import log
from .embedding import vector, e5, CONCEPTS


class Cosine:
    def __init__(self, documents):
        self.index = defaultdict(list)
        df = Counter()
        for terms in documents.values():
            df.update({CONCEPTS.get(w, w) for w in terms})
        self.idf = {w: log((1+len(documents))/(1+n)) if n < len(documents) else 1e-6 for w, n in df.items()}
        for key, terms in documents.items():
            for term, value in vector(terms, self.idf).items():
                self.index[term].append((key, value))

    def scores(self, terms):
        scores = Counter()
        for term, weight in vector(terms, self.idf).items():
            for key, value in self.index.get(term, ()):
                scores[key] += weight*value
        return scores


class Dense:
    def __init__(self):
        self.cache = {}

    def _batch(self, missing):
        import hashlib
        import numpy as np
        from .dataset import DATA
        from tempfile import NamedTemporaryFile
        directory = DATA / "indices"
        directory.mkdir(exist_ok=True)
        digest = hashlib.sha256("\0".join(missing).encode()).hexdigest()
        path = directory / f"e5-small-v1-{digest}.npy"
        if path.exists():
            return np.load(path, allow_pickle=False)
        vectors = e5().encode(["passage: "+s for s in missing], normalize_embeddings=True)
        with NamedTemporaryFile(dir=directory, delete=False) as f:
            np.save(f, vectors, allow_pickle=False)
        Path(f.name).replace(path)
        return vectors

    def encode(self, docs):
        missing = [text for text in docs if text not in self.cache]
        if missing:
            vectors = self._batch(missing)
            self.cache.update(zip(missing, vectors, strict=True))

    def scores(self, question, docs):
        import numpy as np
        self.encode(docs.values())
        query = e5().encode("query: "+question, normalize_embeddings=True)
        scores = np.stack([self.cache[text] for text in docs.values()]) @ query
        return dict(zip(docs, scores.tolist()))
