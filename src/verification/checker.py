"""Verify a short Geo answer against the visible path, never against evaluation labels."""
from src.graph.knowledge import parse_edge
from src.retrieval.tokenizer import tokens


def check(parsed,hits,graph):
    if graph["status"]!="complete" or graph["conflict"] or not graph["paths"]:
        return {"verified":False,"reason":graph["status"]}
    path = graph["paths"][0]
    expected = path["evidence_ids"]
    edges = {d["id"]:parse_edge(d["id"],d["text"]) for d in hits}
    chain = [edges.get(i) for i in expected]
    nodes = path["nodes"]
    valid = bool(chain) and len(chain)+1==len(nodes) and all(
        edge and edge.source.public()==nodes[i] and edge.target.public()==nodes[i+1]
        for i,edge in enumerate(chain)) and nodes[-1]["type"]==graph["target"]
    target = tokens(nodes[-1]["name"])
    actual = tokens(parsed["answer"])
    supported = valid and actual in (target, target+[graph["target"]])
    citations = set(parsed["citations"])
    refs = not parsed["invalid_citations"] and citations == set(expected)
    reason = ("broken_path" if not valid else "unsupported_answer" if not supported else
              "citation_error" if not refs else "ok")
    return dict(verified=bool(supported and refs),reason=reason,path_complete=bool(valid),
                fact_supported=bool(supported),citation_complete=refs)
