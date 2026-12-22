from collections import Counter
from statistics import mean
from src.retrieval.tokenizer import tokens


def f1(pred, gold):
    a, b = tokens(pred), tokens(gold)
    return 2*sum((Counter(a) & Counter(b)).values()) / max(1, len(a)+len(b))


def evaluate(q, result):
    hits = [doc["id"] for doc in result["evidence"]]
    gold = set(q["evidence_ids"])
    scores = {}
    if gold and result["mode"] != "M0":
        for k in (1, 5):
            scores[f"recall@{k}"] = len(gold.intersection(hits[:k])) / len(gold)
        if q["hop_count"] > 1:
            scores["chain@5"] = int(gold.issubset(hits[:5]))
    if "answer" in result:
        answer = result["answer"]
        answered = answer != "UNKNOWN"
        correct = any(tokens(answer) == tokens(a) for a in q["answers"])
        if q["answerable"]:
            scores.update(em=int(correct), f1=max(f1(answer, a) for a in q["answers"]))
        else:
            scores["correct_refusal"] = int(not answered)
        scores.update(accuracy=int(correct if q["answerable"] else not answered),
                      coverage=int(answered), wrong_assertion=int(answered and not correct))
        if answered:
            scores["conditional_wrong_assertion"] = int(not correct)
            if result["mode"] != "M0":
                scores["unsupported_proxy"] = int(not correct or not gold.issubset(hits))
    return scores


def summarize(items):
    metrics = [r["metrics"] for r in items]
    keys = sorted({k for m in metrics for k in m})
    if any("coverage" in m for m in metrics):
        keys = sorted(set(keys) | {"conditional_wrong_assertion"})
    stats = {"n": len(items)}
    for k in keys:
        values = [m[k] for m in metrics if k in m]
        stats[k] = {"value": round(mean(values), 6) if values else None, "n": len(values)}
    return stats
