"""Verify or warm the retrieval index. E5 passage vectors persist across runs."""
import argparse
from src.retrieval.hybrid import Retriever


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--corpus", choices=["geo", "xquad"], default="geo")
    cli.add_argument("--encoder", choices=["concept", "e5"], default="concept")
    args = cli.parse_args()
    engine = Retriever(args.corpus, args.encoder)
    docs, bm, cosine = engine.index(engine.docs, None)
    if engine.dense:
        engine.dense.encode([d["text"] for d in docs.values()])
    print(f"{len(docs)} documents, {len(bm.postings)} BM25 terms, encoder={args.encoder}")
