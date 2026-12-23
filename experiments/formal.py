"""Frozen geo benchmark. Only the evaluator receives labels and intervention flags."""
import argparse
import fcntl
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path

from src.calibration.features import candidates
from src.calibration.model import WEIGHTS, load
from src.evaluation.metrics import evaluate
from src.generation.ollama import MODEL, OllamaClient, status
from src.pipeline import run, retriever
from src.retrieval.dataset import DATA, public_input, read
from src.retrieval.reranker import rerank

ROOT = DATA.parent
BASE = {f"M{i}": {} for i in range(6)}
SEARCH = {**BASE, "BFS": {"algorithm":"bfs"}, "Dijkstra":{"algorithm":"dijkstra"},
          "flat":{}, "no_calibration":{"calibration":False},
          "no_contrastive":{"contrastive":False}, "no_refetch":{"correction":False}}
GENERATE = {**BASE, "no_check":{"verification":False, "refetch":True},
            "no_calibration":{"calibration":False}, "no_contrastive":{"contrastive":False}}


def predict(name, params, question, docs, client):
    if name == "flat":
        # Same entry scorer as M4. Fill remaining slots with M2 instead of traversal.
        start = time.perf_counter()
        engine = retriever()
        graph, rows = candidates(engine, question, docs)
        ids = [r["id"] for r in rerank(rows, load())[:1]]
        ids.extend(d["id"] for d in engine.search(question, "M2", 5, docs))
        hits = [graph.docs[i] for i in list(dict.fromkeys(ids))[:5]]
        return dict(mode="M4", evidence=hits, retrieval_s=time.perf_counter()-start)
    mode = name if name in BASE else "M3" if name in ("BFS","Dijkstra") else "M5"
    return run(question, mode, docs=docs, client=client, retrieve_only=client is None,
               budget=32, k=5, **params)


def score(q, result):
    m = evaluate(q, result)
    if result["mode"] != "M0":
        m["retrieval_ms"] = result["retrieval_s"]*1000
    if "graph" in result:
        g = result["graph"]
        m.update(expanded=g["expanded"], search_ms=g["search_ms"])
        if q["answerable"]:
            m["path_match"] = int(g["status"]=="complete" and
                                  g["paths"][0]["evidence_ids"]==q["evidence_ids"])
    if "correct_refusal" in m:
        m["refusal_"+q["case"]] = m["correct_refusal"]
    return m


def manifest(split, methods, backend, limit):
    files = [DATA/f"processed/{split}.jsonl", DATA/"corpus/geo.jsonl",
             DATA/"corpus/aliases.jsonl", WEIGHTS, Path(__file__), *sorted((ROOT/"src").rglob("*.py"))]
    return dict(split=split, methods=methods, backend=backend, limit=limit, seed=57, k=5,
                budget=32, encoder="concept", hashes={
                    str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


def recover(path):
    seen = set()
    with path.open("a+b") as f:
        f.seek(0)
        while line := f.readline():
            if not line.endswith(b"\n"):
                f.seek(-len(line), 1)
                f.truncate()
                break
            row = json.loads(line)
            key = row["id"],row["method"]
            if key in seen:
                raise ValueError("duplicate checkpoint")
            seen.add(key)
    return seen


def execute(folder, split, methods, client=None, limit=0, backend="retrieval"):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        spec = manifest(split, methods, backend, limit)
        meta = folder/"manifest.json"
        if meta.exists():
            if json.loads(meta.read_text())["spec"] != spec:
                raise ValueError("Protocol changed. Choose a new run directory.")
        else:
            rev = subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True)
            meta.write_text(json.dumps(dict(spec=spec,commit=rev.stdout.strip()),indent=2))
        rows = read(DATA/f"processed/{split}.jsonl")
        random.Random(57).shuffle(rows)
        rows = rows[:limit or None]
        total = len(rows)*len(methods)
        log = folder/"predictions.jsonl"
        seen = recover(log)
        initial = len(seen)
        start = time.monotonic()
        corpus = retriever().docs
        with log.open("a") as out, (folder/"errors.jsonl").open("a") as errors:
            for i,q in enumerate(rows):
                todo = [n for n in methods if (q["id"],n) not in seen]
                if not todo:
                    continue
                query, visible = public_input(q,corpus)
                docs = visible if q["exclude"] or q["inject"] else None
                for name in todo:
                    for attempt in range(2):
                        try:
                            result = predict(name,methods[name],query["question"],docs,client)
                            metrics = score(q,result)
                            break
                        except Exception as exc:
                            print(json.dumps(dict(id=q["id"],method=name,error=repr(exc),
                                                  attempt=attempt+1)),file=errors,flush=True)
                            if attempt:
                                raise
                            time.sleep(1)
                    record = dict(id=q["id"],method=name,case=q["case"],task=q["task"],
                                  metrics=metrics,result=result)
                    print(json.dumps(record,ensure_ascii=False),file=out,flush=True)
                    seen.add((q["id"],name))
                    n = len(seen)
                    if client or n%60==0 or n==total:
                        eta = (time.monotonic()-start)*(total-n)/(n-initial)
                        print(f"[{'='*int(20*n/total):20}] {n}/{total} ETA {eta:.0f}s",flush=True)
        if len(seen)!=total:
            raise ValueError("unexpected checkpoint count")
        (folder/"complete").write_text(str(total))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate",action="store_true")
    p.add_argument("--split",choices=["dev","test"],default="test")
    p.add_argument("--limit",type=int,default=0)
    p.add_argument("--name")
    a = p.parse_args()
    backend = "retrieval"
    client = None
    if a.generate:
        if status()!="ready":
            p.error("Local Ollama model unavailable")
        client = OllamaClient(retries=0)
        backend = MODEL
    name = a.name or f"formal-{a.split}-{'answers' if client else 'search'}-{a.limit}"
    execute(ROOT/"results/runs"/name,a.split,GENERATE if client else SEARCH,client,a.limit,backend)
