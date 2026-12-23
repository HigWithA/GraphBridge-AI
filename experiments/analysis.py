"""Offline postprocessing for the fixed geo benchmark. No model calls."""
import csv
import json
import random
from collections import defaultdict
from statistics import mean
from xml.sax.saxutils import escape

from src.retrieval.dataset import DATA, read


def bars(path, title, subtitle, pairs, percent=True):
    values = [(name, v) for name, v in pairs if v is not None]
    if not values:
        return
    height = 118 + 45 * len(values)
    scale = 1 if percent else max(v for _, v in values) or 1
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="780" height="{height}" '
           f'viewBox="0 0 780 {height}"><rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial, PingFang SC, sans-serif" fill="#162849">',
           f'<text x="24" y="36" font-size="22" font-weight="bold">{escape(title)}</text>',
           f'<text x="24" y="65" font-size="15" fill="#546681">{escape(subtitle)}</text>']
    for i, (label, v) in enumerate(values):
        y = 94 + i * 45
        value = f"{v:.2%}" if percent else f"{v:.3f}"
        svg.extend([f'<text x="24" y="{y+16}">{escape(label)}</text>',
                    f'<rect x="182" y="{y}" width="475" height="20" fill="#eef3fc"/>',
                    f'<rect x="182" y="{y}" width="{475*v/scale:.3f}" height="20" fill="#3964fe"/>',
                    f'<text x="750" y="{y+16}" text-anchor="end">{value}</text>'])
    path.write_text("\n".join(svg+["</g></svg>"]))


def paired(rows, questions, metric, a, b, repetitions=2000):
    values = {(r["id"], r["method"]):r["metrics"][metric] for r in rows if metric in r["metrics"]}
    groups = defaultdict(list)
    for key, q in questions.items():
        if (key,a) in values and (key,b) in values:
            groups[q["district_id"]].append(values[key,a] - values[key,b])
    if not groups:
        return None
    totals = [(sum(v),len(v)) for v in groups.values()]
    rng = random.Random(57)
    def diff(sample):
        return sum(t for t,_ in sample)/sum(n for _,n in sample)
    draws = sorted(diff(rng.choices(totals,k=len(totals))) for _ in range(repetitions))
    return dict(metric=metric, contrast=a+" minus "+b, n=sum(n for _,n in totals),
                districts=len(groups), difference=diff(totals), seed=57, repetitions=repetitions,
                district_bootstrap_95=[draws[int(.025*repetitions)],draws[int(.975*repetitions)-1]])


def review(folder, rows, questions):
    # Independent random sample of answered items per method; extras for diagnosis only.
    rng = random.Random(57)
    selected = []
    for method in sorted({r["method"] for r in rows}):
        pool = [r for r in rows if r["method"]==method]
        answered = [r for r in pool if r["metrics"]["coverage"]]
        sample = rng.sample(answered, min(20, len(answered)))
        selected.extend((r,"random") for r in sample)
        for name, predicate in [
            ("conflict", lambda r:r["case"]=="conflict"),
            ("refusal", lambda r:not r["metrics"]["coverage"]),
            ("wrong", lambda r:r["metrics"].get("em")==0 and r["metrics"]["coverage"]),
            ("correct", lambda r:r["metrics"].get("em")==1)]:
            extra = [r for r in pool if predicate(r) and r not in sample]
            if extra:
                item = rng.choice(extra)
                sample.append(item)
                selected.append((item,name))
    rng.shuffle(selected)
    with (folder/"review-key.csv").open("w",newline="") as key:
        writer = csv.writer(key)
        writer.writerow(["code","method","id","sample"])
        sheet = [["code","question","answer","records","cited","unsupported","quote","reason"]]
        for i,(r,kind) in enumerate(selected,1):
            code = f"R{i:04d}"
            writer.writerow([code,r["method"],r["id"],kind])
            result = r["result"]
            docs = result["evidence"]
            records = "\n".join(f'[{j}] {d["text"]}' for j,d in enumerate(docs,1))
            cites = [j for j,d in enumerate(docs,1) if d["id"] in result["citations"]]
            sheet.append([code,questions[r["id"]]["question"],result["answer"],records,
                          str(cites+result.get("invalid_citations",[])),"","",""])
    path = folder/"review.csv"
    if not path.exists():
        with path.open("x",encoding="utf-8-sig",newline="") as out:
            csv.writer(out).writerows(sheet)


def analyze(dest, spec, rows, stats):
    questions = {q["id"]:q for q in read(DATA/f"processed/{spec['split']}.jsonl")}
    base = [f"M{i}" for i in range(6)]
    def chart(name, title, metric, methods, unit, percent=True):
        pairs = [(m,stats[m][metric]["value"]) for m in methods if metric in stats.get(m,{})]
        bars(dest/(name+".svg"),title,spec["split"]+"  /  "+unit,pairs,percent)
    if spec["backend"]=="retrieval":
        chart("recall","前五条证据的平均召回率","recall@5",base,"可答题 · Recall@5")
        chart("chain","两跳证据能否找齐","chain@5",base,"可答多跳题 · Chain@5")
        chart("search","每题平均扩展节点数","expanded",["BFS","Dijkstra","M3"],
              "M3 使用 A* · 出队预算 32 · 越低越省搜索工作量",False)
        chart("ablation","检索消融与完整链命中率","chain@5",
              ["M4","flat","M5","no_calibration","no_contrastive","no_refetch"],
              "flat 与 M4 对照，其余移除项与 M5 对照")
        contrasts = [("chain@5","M3","M2"),("expanded","M3","BFS"),("expanded","M3","Dijkstra")]
    else:
        chart("em","可答题精确匹配率","em",base,"EM · 拒答计作未命中")
        chart("refusal","缺证或冲突时正确拒答的比例","correct_refusal",base,"仅统计应拒答题")
        chart("coverage","实际作答比例","coverage",base,"全部题目")
        chart("latency","平均端到端耗时","latency_s",base,"秒 / 题 · 含直接拒答与重试",False)
        chart("ablation-em","生成消融与精确匹配率","em",
              ["M5","no_check","no_calibration","no_contrastive"],"可答题 · EM")
        contrasts = [("em","M5","M4"),("em","M5","no_check"),("accuracy","M5","M2")]
        review(dest,rows,questions)
    ci = [paired(rows,questions,*args) for args in contrasts]
    (dest/"paired.json").write_text(json.dumps(ci,indent=2)+"\n")


def review_summary(folder):
    """Require a complete probability sample before reporting any estimated rate."""
    with (folder/"review-key.csv").open() as f:
        keys = list(csv.DictReader(f))
    with (folder/"review.csv").open(encoding="utf-8-sig") as f:
        ratings = list(csv.DictReader(f))
    codes = {r["code"]:r for r in ratings}
    if len(codes)!=len(ratings) or set(codes)!={k["code"] for k in keys}:
        raise ValueError("Review codes do not match")
    samples = defaultdict(list)
    for k in keys:
        if k["sample"]!="random":
            continue
        row = codes[k["code"]]
        if row["unsupported"] not in ("0","1") or not row["reason"].strip() or not row["quote"].strip():
            raise ValueError("Pending review: "+k["code"])
        samples[k["method"]].append(int(row["unsupported"]))
    values = {m:dict(rate=mean(v),n=len(v),unsupported=sum(v)) for m,v in samples.items()}
    (folder/"human.json").write_text(json.dumps(values,indent=2)+"\n")
    bars(folder/"human.svg","人工复核的条件幻觉率","随机抽取的已作答样本 · 未作答不计入分母",
         [(m,values[m]["rate"]) for m in sorted(values)])


if __name__=="__main__":
    from pathlib import Path
    import sys
    review_summary(Path(sys.argv[1]))
