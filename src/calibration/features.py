"""Visible-document features for ranking Union entry points."""
from difflib import SequenceMatcher
from src.graph.knowledge import KnowledgeGraph, intent
from src.retrieval.tokenizer import tokens, language
from src.retrieval.hybrid import fuse, rank

FEATURES = ["bm25", "cosine", "entity", "language", "type", "inverse_cost", "connectivity"]


def candidates(engine, question, docs=None, depth=15):
    if docs is None:
        if not hasattr(engine, "graph"):
            engine.graph = KnowledgeGraph(engine.docs)
        graph = engine.graph
    else:
        graph = KnowledgeGraph(docs)
    visible, bm, cosine = engine.index(engine.docs if docs is None else docs, None)
    if not visible:
        return graph, []
    words = engine.alias.expand(tokens(question))
    lexical = bm.scores(words)
    semantic = (cosine.scores(words) if cosine else
                engine.dense.scores(question, {i:d["text"] for i,d in visible.items()}))
    scores = fuse(rank(lexical, max(depth,50)), rank(semantic, max(depth,50)))
    level, names = intent(question, engine.alias)
    maximum = max(lexical.values(), default=1) or 1
    rows = []
    for key in rank(scores, depth):
        edge = graph.edges.get(key)
        if not edge or edge.source.level:
            continue
        source = " ".join(tokens(edge.source.name))
        sim = max((SequenceMatcher(None,source," ".join(n)).ratio() for n in names), default=0)
        connected = level == 1 or bool(graph.outgoing.get(edge.target))
        x = [lexical.get(key,0)/maximum, semantic.get(key,0), sim,
             int(language(question)==visible[key]["language"]), int(edge.target.level==level),
             1/(1+(level or 1)*(1.5-0.5*sim)), int(connected)]
        rows.append(dict(id=key, x=x, base=scores[key]*30.5))
    return graph, rows
