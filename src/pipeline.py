import re
from time import perf_counter
from functools import lru_cache

from src.graph.search import retrieve
from src.retrieval.reranker import ranked_search
from src.verification.correction import verify_answer
from src.generation.ollama import OllamaClient
from src.generation.prompts import prompt
from src.retrieval.hybrid import Retriever


@lru_cache(maxsize=4)
def retriever(corpus="geo", encoder="concept", aliases=True):
    return Retriever(corpus, encoder, aliases)


def parse(raw, hits):
    indices = [int(n) for n in re.findall(r"\[(\d+)\]", raw)]
    citations = list(dict.fromkeys(hits[n-1]["id"] for n in indices if 0 < n <= len(hits)))
    text = re.sub(r"\[\d+\]", "", raw).strip().strip(" .。।")
    if not text:
        raise ValueError("empty model answer")
    answer = "UNKNOWN" if text.upper() == "UNKNOWN" else text
    return dict(answer=answer, citations=citations,
                invalid_citations=[i for i in indices if not 0 < i <= len(hits)])


def events(question, mode="M2", k=5, corpus="geo", encoder="concept", aliases=True,
           client=None, docs=None, retrieve_only=False, algorithm="astar", budget=32,
           calibration=True, contrastive=True, correction=True, verification=True, refetch=None):
    start = perf_counter()
    graph = None
    if mode in ("M3","M4","M5"):
        if corpus != "geo":
            raise ValueError("Graph search requires the geo corpus")
        engine = retriever(corpus, encoder, aliases)
        if mode=="M3":
            hits, graph = retrieve(engine, question, docs, algorithm, budget, k)
        else:
            hits, graph = ranked_search(engine,question,docs,algorithm,budget,k,calibration,
                                        contrastive,mode=="M5" and (correction and verification if refetch is None else refetch))
    else:
        hits = [] if mode == "M0" else retriever(corpus, encoder, aliases).search(question, mode, k, docs)
    info = dict(mode=mode, evidence=hits, retrieval_s=perf_counter()-start)
    if graph is not None:
        info["graph"] = graph
    yield {"retrieval": info}
    if retrieve_only:
        return
    if graph and graph["status"] != "complete":
        if mode=="M5" and verification:
            info = dict(info,verification={"verified":False,"reason":graph["status"]},history=[],retry_count=0)
        yield {"result": dict(**info, answer="UNKNOWN", citations=[], invalid_citations=[],
                              raw="", usage={}, model=None, elapsed_s=perf_counter()-start)}
        return
    client = client or OllamaClient()
    if mode=="M5" and verification:
        # Hold generated text until it has been checked. Never stream a rejected draft.
        final = verify_answer(graph["effective_question"],hits,graph,client,parse,correction)
        final["elapsed_s"] = perf_counter()-start
        refs = "".join(f"[{i}]" for i,d in enumerate(hits,1) if d["id"] in final["citations"])
        yield {"token": (final["answer"]+" "+refs).strip()}
        yield {"result": dict(**info,**final)}
        return
    parts = []
    for event in client.stream(prompt(question, mode, hits)):
        if "token" in event:
            parts.append(event["token"])
            yield event
        else:
            raw = "".join(parts)
            yield {"result": dict(**info, **parse(raw, hits), model=client.model,
                                  raw=raw, usage=event["usage"], elapsed_s=perf_counter()-start)}


def run(*args, **kwargs):
    last = list(events(*args, **kwargs))[-1]
    return last["result"] if "result" in last else last["retrieval"]
