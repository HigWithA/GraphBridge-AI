from random import Random
from src.retrieval.dataset import DATA, read, public_input
from src.retrieval.hybrid import Retriever
from .features import candidates
from .model import fit


def examples(split):
    if split not in ("train","dev"):
        raise ValueError("Only train/dev allowed")
    engine = Retriever()
    for row in read(DATA / f"processed/{split}.jsonl"):
        query, visible = public_input(row,engine.docs)
        _, items = candidates(engine,query["question"],visible if row["inject"] or row["exclude"] else None)
        yield row, items


def training():
    # The first document in an answerable chain is the supervised entry point.
    return [[(r["x"],int(r["id"] in q["evidence_ids"][:1])) for r in items]
            for q,items in examples("train")]


def train(groups, shots=200, seed=57):
    if not 0 <= shots <= len(groups):
        raise ValueError("Invalid number of training questions")
    order = Random(seed).sample(groups,len(groups))
    return dict(fit(order[:shots]), seed=seed)
