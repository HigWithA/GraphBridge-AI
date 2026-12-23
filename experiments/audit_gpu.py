"""Recheck the frozen run and measure the effect of answer formatting without regeneration."""
import csv
import hashlib
import json
from collections import Counter

from experiments.formal import DATA, ROOT, GENERATE, manifest, read, score
from src.evaluation.metrics import summarize
from src.retrieval.tokenizer import tokens


def without_suffix(text):
    words = tokens(text)
    return words[:-1] if words and words[-1] in ("district", "upazila") else words


def audit():
    folder = ROOT / "results/runs/formal-gpu-7"
    dest = ROOT / "results/formal"
    spec = json.loads((folder/"manifest.json").read_text())["spec"]
    if spec != manifest("test", GENERATE, spec["backend"], 0) or (
            hashlib.sha256((ROOT/"experiments/gpu.py").read_bytes()).hexdigest()!=spec["backend"]["runner"]):
        raise ValueError("Code or data changed")
    questions = {q["id"]:q for q in read(DATA/"processed/test.jsonl")}
    rows = read(folder/"predictions.jsonl")
    expected = {(key,method) for key in questions for method in GENERATE}
    if len(rows)!=len(expected) or {(r["id"],r["method"]) for r in rows}!=expected:
        raise ValueError("Unexpected question and method pairs")
    calls = Counter()
    for row in rows:
        result = row["result"]
        if score(questions[row["id"]],result)!=row["metrics"]:
            raise ValueError(row["id"])
        for step in result.get("history") or [result]:
            usage = step["usage"]
            if usage:
                if usage["size_vram"]<=0:
                    raise ValueError("GPU allocation missing")
                calls[usage["done_reason"]] += 1
    summary = json.loads((folder/"summary.json").read_text())["all"]
    output = []
    for method in GENERATE:
        batch = [r for r in rows if r["method"]==method]
        if summarize(batch)!=summary[method]:
            raise ValueError(method)
        eligible = [r for r in batch if "em" in r["metrics"]]
        relaxed = sum(any(without_suffix(r["result"]["answer"])==tokens(answer)
                          for answer in questions[r["id"]]["answers"]) for r in eligible)
        refused = [r for r in eligible if not r["metrics"]["coverage"]]
        output.append(dict(method=method,answerable=len(eligible),
                           strict_hits=sum(r["metrics"]["em"] for r in eligible),
                           suffix_adjusted_hits=relaxed,
                           false_refusals=len(refused),
                           false_refusals_at_limit=sum(r["result"]["usage"].get("done_reason")=="length"
                                                       for r in refused),
                           **{k:summary[method][k]["value"] for k in
                              ("em","f1","accuracy","coverage","correct_refusal","latency_s")}))
    with (dest/"gpu-audit.csv").open("w",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=output[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    print(len(rows), "verified records", dict(calls))


if __name__=="__main__":
    audit()
