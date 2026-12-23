"""Summarize only completed runs. Never infer hallucination from answer mismatch."""
import csv
import json
from pathlib import Path
from src.evaluation.metrics import summarize
from src.retrieval.dataset import read, DATA


def report(folder, dest=None):
    dest = dest or folder
    spec = json.loads((folder/"manifest.json").read_text())["spec"]
    rows = read(folder/"predictions.jsonl")
    keys = {(r["id"],r["method"]) for r in rows}
    ids = {q["id"] for q in read(DATA/f"processed/{spec['split']}.jsonl")}
    if not spec["limit"] and keys != {(i,m) for m in spec["methods"] for i in ids}:
        raise ValueError("missing or unknown rows")
    if len(keys)!=len(rows) or len(rows)!=int((folder/"complete").read_text()):
        raise ValueError("incomplete run")
    dest.mkdir(exist_ok=True,parents=True)
    stats = {}
    with (dest/"metrics.csv").open("w",newline="") as out:
        w = csv.writer(out)
        w.writerow(["group","method","metric","mean","n"])
        for group in ["all", *sorted({r["task"] for r in rows})]:
            stats[group] = {}
            for name in spec["methods"]:
                batch = [r for r in rows if r["method"]==name and group in ("all",r["task"])]
                summary = summarize(batch)
                stats[group][name] = summary
                for key,v in summary.items():
                    if key!="n":
                        w.writerow([group,name,key,v["value"],v["n"]])
    (dest/"summary.json").write_text(json.dumps(stats,indent=2)+"\n")
    (dest/"protocol.json").write_text(json.dumps(spec,indent=2)+"\n")
    from experiments.analysis import analyze
    analyze(dest,spec,rows,stats["all"])


if __name__=="__main__":
    import sys
    report(*map(Path,sys.argv[1:]))
