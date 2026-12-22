"""Small L2-regularized logistic and pairwise hinge models."""
import json
import math
from functools import lru_cache
from pathlib import Path
from .features import FEATURES

WEIGHTS = Path(__file__).with_name("weights.json")


def dot(w, x):
    return sum(a*b for a,b in zip(w,x,strict=True))


def sigmoid(z):
    return 1/(1+math.exp(-max(-40,min(40,z))))


def fit(groups):
    w = [0.] * len(FEATURES)
    v = w.copy()
    b = 0.
    points, pairs = [], []
    for group in groups:
        positives = [x for x,y in group if y]
        # Highest ranked false matches are the hard negatives.
        negatives = [x for x,y in group if not y][:4]
        points.extend((x,1) for x in positives)
        points.extend((x,0) for x in negatives)
        pairs.extend([a-b for a,b in zip(p,n)] for p in positives for n in negatives)
    for epoch in range(18):
        lr = 0.16/(1+epoch/6)
        for x,y in points:
            delta = sigmoid(dot(w,x)+b)-y
            b -= lr*delta
            for j,t in enumerate(x):
                w[j] -= lr*(delta*t+0.01*w[j])
        for diff in pairs:
            active = dot(v,diff)<0.5
            for j,t in enumerate(diff):
                v[j] -= lr*(0.01*v[j]-active*t)
    return dict(features=FEATURES, logistic=w, bias=b, hinge=v, questions=len(groups),
                examples=len(points), pairs=len(pairs))


@lru_cache(maxsize=1)
def load():
    model = json.loads(WEIGHTS.read_text())
    if model["features"] != FEATURES:
        raise ValueError("Incompatible feature schema")
    return model
