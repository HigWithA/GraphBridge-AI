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
        if q["answerable"]:
            scores["false_refusal"] = int(not answered)
        if "raw" in result:
            import re
            raw_text = re.sub(r"\[\d+\]", "", result["raw"])
            if q["answerable"]:
                scores["raw_em"] = int(any(tokens(raw_text)==tokens(a) for a in q["answers"]))
        if "elapsed_s" in result and result.get("model") != "scripted-fault":
            scores["latency_s"] = result["elapsed_s"]
        if gold and result["mode"] != "M0" and "citations" in result:
            cited = set(result["citations"])
            total = len(cited) + len(result.get("invalid_citations",[]))
            scores["citation_precision"] = len(cited & gold)/max(1,total)
            scores["citation_recall"] = len(cited & gold)/len(gold)
        if result.get("history"):
            draft = result["history"][0]
            predicted = not draft["verification"]["verified"]
            suffix = ["district" if q["hop_count"]==2 else "upazila"]
            fault = (not any(tokens(draft["answer"]) in (tokens(x),tokens(x)+suffix) for x in q["answers"])
                     or set(draft["citations"]) != gold or bool(draft["invalid_citations"]))
            if predicted:
                scores["fault_precision"] = int(fault)
            if fault:
                scores["fault_recall"] = int(predicted)
                scores["correction_success"] = int(correct and set(result["citations"])==gold)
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
