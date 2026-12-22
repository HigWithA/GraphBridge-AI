from collections import Counter, defaultdict
from math import log1p


class BM25:
    def __init__(self, documents, k1=1.5, b=0.75):
        self.postings = defaultdict(list)
        self.n = len(documents)
        avg = sum(map(len, documents.values())) / max(self.n, 1) or 1
        for key, terms in documents.items():
            penalty = k1 * (1-b + b*len(terms)/avg)
            for term, tf in Counter(terms).items():
                self.postings[term].append((key, tf*(k1+1)/(tf+penalty)))

    def scores(self, query):
        score = Counter()
        for term in sorted(set(query)):
            hits = self.postings.get(term, ())
            idf = log1p((self.n-len(hits)+0.5)/(len(hits)+0.5))
            for key, weight in hits:
                score[key] += weight*idf
        return score
