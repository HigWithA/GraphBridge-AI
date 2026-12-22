"""Separate retrieval ablations from controlled draft-error replay."""
from collections import defaultdict
from datetime import datetime, timezone
import json

from scripts.build_stress_data import stress
from src.pipeline import run, retriever
from src.calibration.features import candidates
from src.retrieval.reranker import rerank, load
from src.retrieval.dataset import DATA, public_input, read
from src.evaluation.metrics import evaluate, summarize


class Replay:
    model = "scripted-fault"
    def __init__(self, drafts):
        self.drafts = iter(drafts)

    def stream(self, prompt):
        yield {"token":next(self.drafts)}
        yield {"usage":{}}


def ablate():
    out = DATA.parent/"results/learning"
    out.mkdir(parents=True,exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = DATA.parent/"results/runs"/("ablation-"+stamp)
    folder.mkdir(parents=True)
    dev = read(DATA/"processed/dev.jsonl")
    corpus = read(DATA/"corpus/geo.jsonl")
    records = defaultdict(list)
    with (folder/"predictions.jsonl").open("w") as log:
        def record(label,q,r):
            item = dict(id=q["id"], condition=label, metrics=evaluate(q,r), **r)
            if "answer" in r:
                item["metrics"]["safe_output"] = int(r["answer"]=="UNKNOWN" or
                    (r["answer"] in q["answers"] and set(r["citations"])==set(q["evidence_ids"])))
            elif "graph" in r:
                complete = r["graph"]["status"]=="complete"
                item["metrics"]["resolved"] = int(
                    (not complete and not q["answerable"]) or
                    (complete and q["answerable"] and
                     r["graph"]["paths"][0]["evidence_ids"]==q["evidence_ids"]))
            print(json.dumps(item,ensure_ascii=False),file=log)
            records[label].append({"metrics":item["metrics"]})
        for q in dev:
            query,visible = public_input(q,corpus)
            docs = visible if q["exclude"] or q["inject"] else None
            # Preserve the learned entry-point scorer but do not traverse its chosen edges.
            engine = retriever()
            graph, roots = candidates(engine,query["question"],docs)
            picked = [r["id"] for r in rerank(roots,load())[:5]]
            initial = engine.search(query["question"],"M2",5,docs)
            ids = list(dict.fromkeys(picked[:1]+[d["id"] for d in initial]))[:5]
            record("no_traversal",q,dict(mode="M4",evidence=[graph.docs[i] for i in ids]))
            for name,mode,params in [
                ("M2","M2",{}),("M3","M3",{}),("M4","M4",{}),("M5","M5",{}),
                ("no_calibration","M5",dict(calibration=False)),
                ("no_contrastive","M5",dict(contrastive=False)),
                ("no_refetch","M5",dict(correction=False))]:
                record(name,q,run(query["question"],mode,docs=docs,retrieve_only=True,**params))
        for q in stress():
            query,visible = public_input(q,corpus)
            for mode in ("M3","M4","M5"):
                result = run(query["question"],mode,aliases=q["aliases"],
                             docs=visible if q["inject"] else None,retrieve_only=True)
                record("stress/"+q["case"]+"/"+mode,q,result)
        # Fixed fault injection. The harness supplies drafts, never labels to the checker.
        for q in [r for r in dev if r["task"]=="en_multi"][:10]:
            name = q["answers"][0]
            for case,drafts in {"partial":[name+" [2]"],"wrong":["Invalid [1][2]"]*2,
                                "correct":[name+" [1][2]"],"retry":["Invalid",name+" [1][2]"]}.items():
                for method,params in [("full",{}),("no_check",dict(verification=False)),
                                      ("no_correction",dict(correction=False))]:
                    result = run(q["question"],"M5",client=Replay(drafts),**params)
                    record("fault/"+case+"/"+method,q,result)
    stats = {k:summarize(v) for k,v in records.items()}
    (out/"ablation.json").write_text(json.dumps(stats,indent=2,sort_keys=True)+"\n")
    print(folder)
    for k,v in stats.items():
        print(k,{i:s["value"] for i,s in v.items() if i in ("chain@5","resolved","accuracy","safe_output")})


if __name__=="__main__":
    ablate()
