from difflib import get_close_matches
from src.calibration.features import candidates
from src.calibration.model import dot, load, sigmoid
from src.graph.knowledge import intent
from src.graph.search import search
from .tokenizer import tokens


def rerank(rows, model, calibration=True, contrastive=True):
    def score(row):
        x = row["x"]
        value = row["base"]
        if calibration:
            value += sigmoid(dot(model["logistic"],x)+model["bias"])
        if contrastive:
            value += dot(model["hinge"],x)
        return value
    return sorted([dict(r,score=score(r)) for r in rows], key=lambda r:-r["score"])


def repair_mention(question, graph, alias):
    """Only try one unambiguous single-character edit of a long English mention."""
    level, names = intent(question,alias)
    if not level or len(names)!=1:
        return None
    name = next(iter(names))
    original = " ".join(name)
    if name in graph.entities or name in alias.mapping or len(original)<6 or not original.isascii():
        return None
    nearest = get_close_matches(original, [" ".join(k) for k in graph.entities], n=2, cutoff=0.81)
    def one_edit(a,b):
        if len(a)>len(b):
            return one_edit(b,a)
        if len(a)==len(b):
            return sum(x!=y for x,y in zip(a,b))==1
        return len(b)==len(a)+1 and any(b[:i]+b[i+1:]==a for i in range(len(b)))
    if len(nearest)!=1 or not one_edit(original,nearest[0]):
        return None
    return " ".join(tokens(question)).replace(original,nearest[0],1)


def ranked_search(engine,question,docs,algorithm,budget,k,calibration,contrastive,retry):
    attempts = []
    current = question
    for iteration in range(1+int(retry)):
        graph, rows = candidates(engine,current,docs,60 if iteration else 15)
        ordered = rerank(rows,load(),calibration,contrastive)
        pool = ordered[:20 if iteration else 5]
        hits, info = search(graph,current,engine.alias,pool,algorithm,budget,k)
        attempts.append(dict(question=current,status=info["status"],ranked=pool))
        if info["status"]!="no_path" or iteration or not retry:
            break
        current = repair_mention(question,graph,engine.alias) or question
    info.update(retrieval_attempts=attempts, effective_question=current,
                candidate_ids=[x["id"] for x in pool])
    return hits,info
