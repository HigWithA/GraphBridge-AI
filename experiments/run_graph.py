"""Compare M2, typed adjacency lookup and three search strategies on identical views."""
import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import mean

from src.evaluation.metrics import evaluate, summarize
from src.graph.knowledge import KnowledgeGraph, intent
from src.graph.search import search
from src.retrieval.dataset import DATA, public_input, read
from src.retrieval.hybrid import Retriever


def direct(graph, question, aliases):
    """No lexical ranking or frontier. Follow the typed relation once or twice."""
    level, names = intent(question, aliases)
    frontier = [(node, []) for name in sorted(names) for node in
                sorted(graph.entities.get(name, ()), key=lambda n:n.name)]
    for _ in range(level or 0):
        frontier = [(e.target, chain+[e.doc]) for node, chain in frontier
                    for e in graph.outgoing.get(node, ())]
    keys = dict.fromkeys(i for _, path in frontier for i in path)
    return [graph.docs[i] for i in keys][:5]


def experiment(split="dev"):
    if split not in ("pilot","dev"):
        raise ValueError("only pilot and dev are available")
    rows = read(DATA / ("processed/dev.jsonl" if split == "dev" else "pilot/processed/train.jsonl"))
    engine = Retriever()
    base = KnowledgeGraph(engine.docs)
    folder = DATA.parent / "results/runs" / datetime.now(timezone.utc).strftime("graph-%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    records = defaultdict(list)
    with (folder/"paths.jsonl").open("w") as out:
        for row in rows:
            query, visible = public_input(row, engine.docs)
            changed = row["exclude"] or row["inject"]
            graph = KnowledgeGraph(visible) if changed else base
            q = query["question"]
            candidates = engine.search(q, "M2", 5, visible if changed else None)

            def log(name, docs, info=None):
                result = dict(evidence=docs, mode="M2" if name=="M2" else "M3")
                item = dict(id=row["id"], method=name, case=row["case"], task=row["task"],
                            evidence_ids=[d["id"] for d in docs], metrics=evaluate(row,result))
                if info:
                    item["graph"] = info
                records[name].append(item)
                print(json.dumps(item, ensure_ascii=False), file=out)

            log("M2", candidates)
            log("direct", direct(graph,q,engine.alias))
            for algorithm in ("bfs","dijkstra","type_only","astar"):
                for budget in (3,32):
                    strategy = "astar" if algorithm == "type_only" else algorithm
                    hits, info = search(graph,q,engine.alias,candidates,strategy,budget,
                                        type_only=algorithm == "type_only")
                    log(f"{algorithm}-{budget}",hits,info)
    report = {"split":split,"corpus":base.stats(),"methods":{}}
    times = {}
    for name, batch in records.items():
        stats = summarize(batch)
        if "graph" in batch[0]:
            graphs = [r["graph"] for r in batch]
            stats.update(expanded=mean(g["expanded"] for g in graphs),
                         popped=mean(g["popped"] for g in graphs),
                         status=Counter(g["status"] for g in graphs))
            times[name] = mean(g["search_ms"] for g in graphs)
        report["methods"][name] = stats
        print(name,stats["recall@5"]["value"],stats["chain@5"]["value"],stats.get("expanded"))
    for filename, data in [("summary",report),("search_ms",times)]:
        (folder/f"{filename}.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(folder)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--split",choices=("dev","pilot"),default="dev")
    experiment(cli.parse_args().split)
