from src.generation.prompts import prompt
from .checker import check


def verify_answer(question,hits,graph,client,parse,correct=True):
    history = []
    request = prompt(question,"M5",hits)
    for attempt in range(1+int(correct)):
        pieces = []
        usage = {}
        for event in client.stream(request):
            if "token" in event:
                pieces.append(event["token"])
            else:
                usage = event["usage"]
        raw = "".join(pieces)
        try:
            parsed = parse(raw,hits)
        except ValueError:
            parsed = dict(answer="UNKNOWN",citations=[],invalid_citations=[])
        verdict = check(parsed,hits,graph)
        history.append(dict(raw=raw,usage=usage,**parsed,verification=verdict))
        if verdict["verified"] or not correct:
            break
        if verdict["reason"]=="citation_error":
            parsed = dict(parsed,citations=graph["paths"][0]["evidence_ids"],invalid_citations=[])
            verdict = check(parsed,hits,graph)
            history[-1]["citation_repair"] = verdict
            break
        if verdict["reason"]!="unsupported_answer":
            break
        request += "\nRecheck the final administrative level. Use its exact name and cite all supporting records."
    if verdict["verified"] and correct:
        parsed["answer"] = graph["paths"][0]["nodes"][-1]["name"]
    elif not verdict["verified"]:
        parsed = dict(answer="UNKNOWN",citations=[],invalid_citations=[])
    return dict(**parsed,model=client.model,raw=raw,usage=usage,verification=verdict,
                history=history,retry_count=len(history)-1)
