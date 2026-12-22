"""Bounded multi-source path search on the typed evidence DAG."""
from heapq import heappop, heappush
from itertools import count
from time import perf_counter

from .knowledge import LEVELS, intent
from src.retrieval.tokenizer import tokens


def similarity(node, names):
    terms = set(tokens(node.name))
    if tuple(tokens(node.name)) in names:
        return 1.0
    return max((len(terms & set(n))/max(1,len(terms | set(n))) for n in names), default=0)


def search(graph, question, aliases, candidates, algorithm="astar", budget=32, k=5, *, type_only=False):
    if algorithm not in ("bfs", "dijkstra", "astar") or min(budget,k) < 1:
        raise ValueError("invalid search parameters")
    start = perf_counter()
    level, names = intent(question, aliases)
    queue, trace, paths = [], [], []
    serial = count()
    roots = {}
    for i, doc in enumerate(candidates):
        edge = graph.edges.get(doc["id"])
        if edge and edge.source.level == 0:
            roots.setdefault(edge.source, i/max(1,len(candidates)))

    def push(node, path, g, sim):
        # A lower bound on remaining cost: one typed step plus semantic penalty per level.
        lower_bound = 1 if type_only else 1+0.5*(1-sim)
        h = (level-node.level)*lower_bound if algorithm == "astar" else 0
        priority = len(path) if algorithm == "bfs" else g+h
        heappush(queue, (priority, next(serial), node, path, g, h, sim))

    if level and names:
        for root, penalty in roots.items():
            push(root, (), penalty, similarity(root, names))
    expanded = 0
    ambiguous = []
    while queue and len(trace) < budget:
        priority, _, node, path, g, h, sim = heappop(queue)
        root = path[0].source if path else node
        trace.append(dict(node=node.public(), root=root.name, g=g, h=h, priority=priority,
                          via=path[-1].doc if path else None))
        if node.level == level:
            if tuple(tokens(root.name)) not in names:
                continue
            # Keep equally supported alternatives, even if the first goal was popped first.
            for last in graph.outgoing[path[-1].source]:
                chain = path[:-1] + (last,)
                paths.append(dict(nodes=[root.public()]+[e.target.public() for e in chain],
                                  evidence_ids=[e.doc for e in chain], cost=g))
            break
        expanded += 1
        outgoing = graph.outgoing.get(node, ())
        if (node.level == 0 and level == 2 and tuple(tokens(node.name)) in names
                and len({e.target for e in outgoing}) > 1):
            ambiguous = [e.doc for e in outgoing]
            break
        for edge in outgoing:
            push(edge.target, path+(edge,), g+1+0.5*(1-sim), sim)

    ids = list(dict.fromkeys(i for path in paths for i in path["evidence_ids"]))
    if ambiguous:
        ids = ambiguous
    conflict = bool(ambiguous) or len({p["nodes"][-1]["name"] for p in paths}) > 1
    status = "complete" if paths else "no_path"
    if not level or not names:
        status = "unsupported_question"
    elif not paths and queue and not conflict:
        status = "budget_exhausted"
    elif conflict:
        status = "conflict"
    if len(ids) > k:
        status = "insufficient_k"
        ids = []
    # Incomplete or truncated paths must never look like verified evidence.
    hits = [graph.docs[i] for i in ids]
    details = dict(algorithm=algorithm, status=status, target=LEVELS[level] if level else None,
                   roots=len(roots), budget=budget, expanded=expanded, popped=len(trace),
                   enqueued=next(serial), trace=trace, paths=paths, conflict=conflict,
                   search_ms=1000*(perf_counter()-start))
    return hits, details


def retrieve(engine, question, docs=None, algorithm="astar", budget=32, k=5):
    from .knowledge import KnowledgeGraph
    candidates = engine.search(question, "M2", 5, docs)
    if docs is None:
        if not hasattr(engine, "graph"):
            engine.graph = KnowledgeGraph(engine.docs)
        graph = engine.graph
    else:
        graph = KnowledgeGraph(docs)
    hits, info = search(graph, question, engine.alias, candidates, algorithm, budget, k)
    info["candidate_ids"] = [d["id"] for d in candidates]
    return hits, info
