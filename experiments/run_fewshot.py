"""Measure entry-point selection before the graph's exact match check."""
from statistics import mean, pstdev
import json

from src.calibration.trainer import examples, training, train
from src.retrieval.dataset import DATA
from src.retrieval.reranker import rerank


def top1(dev, model, calibration, contrastive):
    return mean(int(bool(items) and rerank(items,model,calibration,contrastive)[0]["id"] ==
                    q["evidence_ids"][0]) for q,items in dev if q["answerable"])


def experiment():
    groups = training()
    dev = list(examples("dev"))
    results = {}
    for shots in (0,5,10,20,50,200):
        runs = []
        for seed in (17,37,57,77,97):
            weights = train(groups,shots,seed)
            runs.append(top1(dev,weights,shots>0,shots>0))
        results[shots] = dict(mean=mean(runs),std=pstdev(runs),runs=runs)
        print(shots,mean(runs),pstdev(runs))
    model = train(groups)
    comparison = {label:top1(dev,model,c,t) for label,c,t in [
        ("rrf",False,False),("logistic",True,False),("hinge",False,True),("both",True,True)]}
    print(comparison)
    output = DATA.parent/"results/learning"
    output.mkdir(exist_ok=True,parents=True)
    (output/"fewshot.json").write_text(json.dumps(dict(seeds=[17,37,57,77,97],shots=results,
            top1=comparison,n=sum(q["answerable"] for q,_ in dev)),indent=2)+"\n")


if __name__=="__main__":
    experiment()
