"""Run paired pilot or dev comparisons. The final test set is intentionally excluded."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess

from src.evaluation.metrics import evaluate, summarize
from src.generation.ollama import MODEL
from src.pipeline import retriever, run
from src.retrieval.dataset import DATA, public_input, read


def experiment(split="pilot", retrieve_only=False, encoder="concept", limit=None, aliases=True, include_graph=False, all_modes=False):
    if split not in ("pilot", "dev"):
        raise ValueError("use pilot or dev")
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    path = DATA / ("pilot/processed/train.jsonl" if split == "pilot" else "processed/dev.jsonl")
    rows = read(path)[:limit]
    modes = ["M1", "M2"] if retrieve_only else ["M0", "M1", "M2"]
    if all_modes:
        modes.extend(["M3","M4","M5"])
    elif include_graph:
        modes.append("M3")
    folder = DATA.parent / "results/runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    version = subprocess.run(["git","rev-parse","HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain"], capture_output=True).stdout)
    config = dict(dirty=dirty, split=split, encoder=encoder, aliases=aliases, model=None if retrieve_only else MODEL,
                  k=5, modes=modes, limit=limit, commit=version, seed=57)
    def save(file, value):
        (folder/file).write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n")
    save("config.json", config)
    records = {m: [] for m in modes}
    index = retriever("geo", encoder, aliases)
    with (folder/"predictions.jsonl").open("w") as out:
        for row in rows:
            query, visible = public_input(row, index.docs)
            for m in modes:
                result = run(query["question"], m, encoder=encoder, aliases=aliases,
                             docs=visible if row["inject"] or row["exclude"] else None,
                             retrieve_only=retrieve_only)
                record = dict(id=row["id"], task=row["task"], case=row["case"],
                              metrics=evaluate(row, result), **result)
                print(json.dumps(record, ensure_ascii=False), file=out, flush=True)
                records[m].append(record)
    summary = {m: {"overall": summarize(batch), "by_task": {
        task: summarize([r for r in batch if r["task"] == task])
        for task in sorted(set(r["task"] for r in batch))}} for m,batch in records.items()}
    save("summary.json", summary)
    print(folder)
    for m, stats in summary.items():
        print(m, stats["overall"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--split", choices=["pilot", "dev"], default="pilot")
    cli.add_argument("--encoder", choices=["concept","e5"], default="concept")
    cli.add_argument("--retrieve-only", action="store_true")
    cli.add_argument("--no-aliases", dest="aliases", action="store_false")
    cli.add_argument("--limit", type=int)
    cli.add_argument("--all-modes", action="store_true")
    cli.add_argument("--include-graph", action="store_true")
    experiment(**vars(cli.parse_args()))
