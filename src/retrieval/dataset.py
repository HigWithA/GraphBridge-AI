"""The evaluation harness owns gold rows. Retrieval sees only these projections."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


def read(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def public_input(row, corpus):
    """Apply per-item edits before indexing. Never expose gold IDs or edit flags."""
    hidden = set(row.get("exclude", []))
    docs = [d for d in corpus if d["id"] not in hidden] + row.get("inject", [])
    return {"question": row["question"], "language": row["language"]}, [
        {k: doc[k] for k in ("id", "language", "text")}
        for doc in sorted(docs, key=lambda item: item["id"])]
