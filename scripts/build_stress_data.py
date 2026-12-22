"""Controlled interventions on dev only. Original splits stay read-only."""
from src.retrieval.dataset import DATA, read
from src.graph.knowledge import KnowledgeGraph
from scripts.prepare_data import save, uid


def stress():
    graph = KnowledgeGraph(read(DATA/"corpus/geo.jsonl"))
    dev = read(DATA/"processed/dev.jsonl")
    en = [q for q in dev if q["task"]=="en_multi"]
    bn = [q for q in dev if q["task"]=="cross_multi"]
    for i, q in enumerate(en[:10]):
        first,last = [graph.edges[x] for x in q["evidence_ids"]]
        root, middle = first.source.name, first.target.name
        wrong = next(n for n in sorted({e.target.name for e in graph.edges.values()
                     if e.target.level==2}) if n!=last.target.name)
        def variant(case, question=None, texts=(), reject=False, base=q):
            key = uid(case+base["id"])
            return dict(base, id=key, origin=base["id"], case=case,
                        question=question or base["question"], aliases=case!="alias_gap",
                        answerable=not reject, answers=[] if reject else base["answers"],
                        evidence_ids=[] if reject else base["evidence_ids"],
                        inject=[dict(id=uid(key+str(j)),language="en",text=t)
                                for j,t in enumerate(texts)])
        typo = root[:2]+("x" if root[2:3].lower()!="x" else "z")+root[3:]
        yield variant("typo",q["question"].replace(root,typo))
        yield variant("alias_gap",base=bn[i])
        yield variant("near_name",texts=[f"North {root} Union is in East {middle} Upazila."])
        yield variant("branch",texts=[f"{root} Union is in East {middle} Upazila.",
                        f"East {middle} Upazila is in {wrong} District."],reject=True)
        yield variant("relation",texts=[f"{root} Union borders {wrong} District."])
        yield variant("conflict",texts=[f"{middle} Upazila is in {wrong} District."],reject=True)
        yield variant("incomplete","Which district contains this Union?",reject=True)


if __name__=="__main__":
    rows = list(stress())
    save(DATA/"processed/stress.jsonl",rows)
    print(len(rows),"dev-derived variants")
