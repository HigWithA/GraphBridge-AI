"""Deterministic, district-disjoint benchmark and independent natural QA control."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from random import Random
from unicodedata import normalize

from scripts.download_data import DATA, verify

SEED = 57
SIZES = {"train": 200, "dev": 100, "test": 400}
TASKS = ("bn_single", "cross_single", "en_multi", "cross_multi", "robust")
CASES = ("missing", "broken", "conflict", "similar")


def uid(value):
    return sha256(value.encode()).hexdigest()[:16]


def clean(value):
    return " ".join(normalize("NFC", value).split())


def rows(name):
    data = json.loads((DATA / "raw" / (name + ".json")).read_text())[2]["data"]
    return {r["id"]: (clean(r["name"]), clean(r["bn_name"]),
                      r.get("upazilla_id", r.get("district_id")), r["bbs_code"]) for r in data}


def unique(table):
    counts = [Counter(v[i].casefold() for v in table.values()) for i in (0, 1)]
    return {k: v for k, v in table.items() if v[3] and all(
        v[i] and counts[i][v[i].casefold()] == 1 for i in (0, 1))}


def save(path, items):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in items))


def edge(a, b, level, bn=False):
    if bn:
        return f"{a} ইউনিয়ন {b} উপজেলার অন্তর্গত।"
    return f"{a} Union is in {b} Upazila." if level == 1 else f"{a} Upazila is in {b} District."


def ask(name, task, i):
    if task == "en_multi":
        templates = ["Which district contains the upazila of {} Union?",
                     "In which district is {} Union located?", "Which district does {} Union belong to?"]
    elif task in TASKS[:2]:
        templates = ["{} ইউনিয়ন কোন উপজেলার অন্তর্গত?", "{} ইউনিয়নটি কোন উপজেলায় অবস্থিত?",
                     "কোন উপজেলায় {} ইউনিয়ন অবস্থিত?"]
    else:
        templates = ["{} ইউনিয়ন কোন জেলায় অবস্থিত?", "{} ইউনিয়নটি কোন জেলার অন্তর্গত?",
                     "কোন জেলায় {} ইউনিয়ন অবস্থিত?"]
    return templates[i % len(templates)].format(name)


def build():
    rng = Random(SEED)
    districts, parents, children = map(lambda n: unique(rows(n)), ("districts", "upazilas", "unions"))
    # Exclude ambiguous names, unlinked records and inconsistent BBS hierarchies.
    parents = {p: v for p, v in parents.items() if v[2] in districts and v[3].startswith(districts[v[2]][3])}
    children = {c: v for c, v in children.items() if v[2] in parents and v[3][:8] == parents[v[2]][3][:6] + parents[v[2]][3][-2:]}
    groups = defaultdict(lambda: defaultdict(list))
    for c, (_, _, p, _) in children.items():
        groups[parents[p][2]][p].append(c)
    ids = sorted(groups)
    rng.shuffle(ids)
    # Allocate whole districts by cumulative count of usable two-hop bridges.
    parts = {s: [] for s in SIZES}
    for d in sorted(ids, key=lambda k: -len(groups[k])):
        s = min(SIZES, key=lambda t: sum(len(groups[x]) for x in parts[t]) / SIZES[t])
        parts[s].append(d)
    questions, mono = [], set()
    for split, size in SIZES.items():
        n = size // 5
        pool = [p for d in parts[split] for p in groups[d]]
        rng.shuffle(pool)
        remaining = []
        for p in pool:
            members = groups[parents[p][2]][p]
            rng.shuffle(members)
            remaining.extend(members[1:])
        rng.shuffle(remaining)
        if len(pool) < 3*n or len(remaining) < 2*n:
            raise ValueError((split, len(pool), len(remaining)))
        for task in TASKS:
            for i in range(n):
                multi = task not in TASKS[:2]
                if multi:
                    p = pool.pop()
                    c = groups[parents[p][2]][p][0]
                else:
                    c = remaining.pop()
                    p = children[c][2]
                d = parents[p][2]
                bn = task == "bn_single"
                if bn:
                    mono.add(c)
                lang = "en" if task == "en_multi" else "bn"
                case = CASES[i % 4] if task == "robust" else "normal"
                chain = [uid("u"+c)] + ([uid("p"+p)] if multi else [])
                mask, extra = [], []
                if case in ("missing", "broken"):
                    mask = [chain[-1 if case == "missing" else 0]]
                if case in ("conflict", "similar"):
                    other = rng.choice([x for x in parts[split] if x != d])
                    subject = parents[p][0]
                    if case == "similar":
                        subject = "North " + subject
                        while subject in known_names(parents):
                            subject = "North " + subject
                    extra = [dict(id=uid("extra"+c), language="en",
                                  text=edge(subject, districts[other][0], 2))]
                ok = case in ("normal", "similar")
                answer = (districts[d] if multi else parents[p])[int(bn)]
                questions.append(dict(id=uid("q"+c), split=split, task=task, case=case,
                    language=lang, question=ask(children[c][int(lang=="bn")], task, i),
                    answerable=ok, answers=[answer] if ok else [], hop_count=len(chain),
                    evidence_ids=chain if ok else [], reference_chain=chain, exclude=mask,
                    inject=extra, union_id=c, upazila_id=p, district_id=d, source="geo_template"))
    docs = []
    for c, child in children.items():
        bn = int(c in mono)
        docs.append(dict(id=uid("u"+c), language="bn" if bn else "en",
                         text=edge(child[bn], parents[child[2]][bn], 1, bn)))
    for p, parent in parents.items():
        docs.append(dict(id=uid("p"+p), language="en", text=edge(parent[0], districts[parent[2]][0], 2)))
    aliases = [{"en": v[0], "bn": v[1]} for v in children.values()]
    rng.shuffle(aliases)
    rng.shuffle(docs)
    rng.shuffle(questions)
    return docs, aliases, questions


def known_names(table):
    return {v[0] for v in table.values()}


def natural():
    passages, questions = [], []
    for topic in json.loads((DATA / "raw/xquad.en.json").read_text())["data"]:
        for paragraph in topic["paragraphs"]:
            text = paragraph["context"]
            key = uid(text)
            passages.append(dict(id=key, language="en", text=text))
            for qa in paragraph["qas"]:
                for a in qa["answers"]:
                    start = a["answer_start"]
                    if text[start:start+len(a["text"])] != a["text"]:
                        raise ValueError(qa["id"])
                questions.append(dict(id=qa["id"], language="en", source="xquad.en", split="control",
                    question=qa["question"], answers=[a["text"] for a in qa["answers"]],
                    answerable=True, evidence_ids=[key]))
    return passages, questions


def prepare(pilot=False):
    verify()
    root = DATA / "pilot" if pilot else DATA
    docs, aliases, questions = build()
    if pilot:
        questions = [q for t in TASKS for q in (
            [next(q for q in questions if q["case"] == c and q["split"] == "train") for c in CASES]
            if t == "robust" else [q for q in questions if q["task"] == t and q["split"] == "train"][:4])]
    save(root / "corpus/geo.jsonl", docs)
    save(root / "corpus/aliases.jsonl", aliases)
    for split in (["train"] if pilot else SIZES):
        save(root / f"processed/{split}.jsonl", [q for q in questions if q["split"] == split])
    if not pilot:
        contexts, control = natural()
        save(root / "corpus/xquad.jsonl", contexts)
        save(root / "processed/control.jsonl", control)
        print("XQuAD", len(contexts), len(control))
    print("Geo", len(docs), len(questions))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    prepare(parser.parse_args().pilot)
