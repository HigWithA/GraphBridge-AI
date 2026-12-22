import re
from time import perf_counter
from functools import lru_cache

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
           client=None, docs=None, retrieve_only=False):
    start = perf_counter()
    hits = [] if mode == "M0" else retriever(corpus, encoder, aliases).search(question, mode, k, docs)
    info = dict(mode=mode, evidence=hits, retrieval_s=perf_counter()-start)
    yield {"retrieval": info}
    if retrieve_only:
        return
    client = client or OllamaClient()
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
