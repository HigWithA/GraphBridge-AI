"""Audit evidence, split boundaries, corpus interventions and source consistency."""
import argparse
from collections import Counter
import json
from statistics import mean

from scripts.prepare_data import DATA, SIZES, TASKS, CASES, build, edge, natural, rows, uid, verify
from src.retrieval.dataset import read


def check(condition, message):
    if not condition:
        raise ValueError(message)


def audit(questions, docs):
    corpus = {doc["id"]: doc["text"] for doc in docs}
    check(len(corpus) == len(docs) and all(corpus.values()), "duplicate or empty doc")
    unions, parents, districts = map(rows, ("unions", "upazilas", "districts"))
    owners, seen, bridges = {}, set(), set()
    for q in questions:
        key, split, case = q["id"], q["split"], q["case"]
        c, p, d = q["union_id"], q["upazila_id"], q["district_id"]
        u, v, w = unions[c], parents[p], districts[d]
        check(u[2] == p and v[2] == d and u[3][:8] == w[3] + v[3][-2:], key+" ancestry")
        check(q["question"].strip() and key not in seen and q["question"] not in seen, key+" duplicate")
        seen.update((key, q["question"]))
        check(u[int(q["language"] == "bn")] in q["question"], key+" subject")
        multi = q["task"] in TASKS[2:]
        bn = int(q["task"] == "bn_single")
        chain = [uid("u"+c)] + ([uid("p"+p)] if multi else [])
        for item in ["district:"+d, "parent:"+p, "child:"+c, *chain]:
            check(owners.setdefault(item, split) == split, key+" split leakage")
        check(chain == q["reference_chain"] and len(chain) == q["hop_count"], key+" chain")
        check(corpus.get(chain[0]) == edge(u[bn], v[bn], 1, bn), key+" first edge")
        if multi:
            check(p not in bridges and corpus.get(chain[1]) == edge(v[0], w[0], 2), key+" bridge")
            bridges.add(p)
        ok = case in ("normal", "similar")
        check(q["answerable"] == ok and q["answers"] == ([(w if multi else v)[bn]] if ok else []),
              key+" answer")
        check(q["evidence_ids"] == (chain if ok else []), key+" evidence")
        check(q["exclude"] == {"missing": chain[-1:], "broken": chain[:1]}.get(case, []), key+" mask")
        check(len(q["inject"]) == int(case in ("conflict", "similar")), key+" inject")
        if q["inject"]:
            extra = q["inject"][0]
            check(extra["id"] not in corpus and extra["text"] != corpus[chain[1]], key+" extra")
            check(extra["text"].startswith(v[0]+" Upazila is in ") == (case == "conflict"), key+" conflict")


def lengths(items, field):
    values = [len(x[field]) for x in items]
    return {"min": min(values), "mean": round(mean(values), 2), "max": max(values)}


def report(groups, docs, control, passages):
    folder = DATA.parent / "results/data_statistics"
    folder.mkdir(exist_ok=True, parents=True)
    counts = Counter(q["question"] for q in control)
    duplicates = ["id,multiplicity"] + [f"{q['id']},{counts[q['question']]}" for q in control
                                          if counts[q["question"]] > 1]
    (folder / "xquad_duplicates.csv").write_text("\n".join(duplicates)+"\n")
    table = ["split,total,bn,en,answerable,reject,one_hop,two_hop"]
    stats = {"geo_documents": len(docs), "document_characters": lengths(docs, "text"),
             "xquad": {"questions": len(control), "passages": len(passages), "unique_questions": len(counts)}, "groups": {}}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="640" height="222" viewBox="0 0 640 222">',
           '<rect width="640" height="222" fill="white"/><g font-family="sans-serif" fill="#173446">',
           '<text x="20" y="28" font-size="18">GraphBridge / Geo · Answerable vs. abstain</text>']
    for i, (split, qs) in enumerate(groups.items()):
        n = len(qs)
        bn = sum(q["language"] == "bn" for q in qs)
        ok = sum(q["answerable"] for q in qs)
        one = sum(q["hop_count"] == 1 for q in qs)
        table.append(f"{split},{n},{bn},{n-bn},{ok},{n-ok},{one},{n-one}")
        stats["groups"][split] = {k: Counter(q[k] for q in qs) for k in ("case", "task", "language")}
        stats["groups"][split]["question_characters"] = lengths(qs, "question")
        y = 52 + i*47
        svg.extend([f'<text x="20" y="{y+17}">{split}</text>',
                    f'<rect x="92" y="{y}" width="{ok}" height="23" fill="#097972"/>',
                    f'<rect x="{92+ok}" y="{y}" width="{n-ok}" height="23" fill="#dc8224"/>',
                    f'<text x="{104+n}" y="{y+17}">{ok} / {n-ok}</text>'])
    svg.append('<text x="20" y="207" font-size="13">Teal = answerable    ·    Orange = abstain    ·    Units: questions</text></g></svg>')
    (folder / "splits.csv").write_text("\n".join(table)+"\n")
    (folder / "distribution.svg").write_text("\n".join(svg)+"\n")
    (folder / "summary.json").write_text(json.dumps(stats, indent=2, sort_keys=True)+"\n")
    print(*table, sep="\n")


def validate(pilot=False):
    verify()
    root = DATA / "pilot" if pilot else DATA
    docs = read(root / "corpus/geo.jsonl")
    sizes = {"train": 20} if pilot else SIZES
    groups = {s: read(root / f"processed/{s}.jsonl") for s in sizes}
    questions = sum(groups.values(), [])
    audit(questions, docs)
    expected, aliases, original = build()
    check(expected == docs and aliases == read(root / "corpus/aliases.jsonl"), "corpus mismatch")
    gold = {q["id"]: q for q in original}
    for s, batch in groups.items():
        check(all(q["split"] == s and gold[q["id"]] == q for q in batch), "source or split mismatch")
        check(Counter(q["task"] for q in batch) == {t: sizes[s]//5 for t in TASKS}, "task counts")
        check(all(sum(q["case"] == c for q in batch) == sizes[s]//20 for c in CASES), "case counts")
    if not pilot:
        passages, control = natural()
        check(control == read(root / "processed/control.jsonl") and
              passages == read(root / "corpus/xquad.jsonl"), "control mismatch")
        check(len(set(q["id"] for q in control)) == len(control), "duplicate XQuAD ID")
        report(groups, docs, control, passages)
    print("PASS", len(questions), "geographic questions")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--pilot", action="store_true")
    validate(cli.parse_args().pilot)
