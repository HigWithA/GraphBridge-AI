"""Typed geographic edges parsed only from the visible evidence."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re
from unicodedata import normalize

from src.retrieval.tokenizer import tokens

LEVELS = ("union", "upazila", "district")
RULES = [
    (0, r"(.+?) Union is in (.+?) Upazila\."),
    (1, r"(.+?) Upazila is in (.+?) District\."),
    (0, r"(.+?) ইউনিয়ন (.+?) উপজেলার অন্তর্গত।"),
]


@dataclass(frozen=True)
class Node:
    level: int
    name: str

    def public(self):
        return {"type": LEVELS[self.level], "name": self.name}


@dataclass(frozen=True)
class Edge:
    source: Node
    target: Node
    doc: str


@lru_cache(maxsize=16000)
def parse_edge(doc, text):
    for level, pattern in RULES:
        match = re.fullmatch(normalize("NFC", pattern), normalize("NFC", text.strip()))
        if match:
            a, b = match.groups()
            return Edge(Node(level, a), Node(level+1, b), doc)
    return None


class KnowledgeGraph:
    def __init__(self, documents):
        self.docs = {}
        self.edges = {}
        self.outgoing = defaultdict(list)
        self.nodes = set()
        self.entities = defaultdict(set)
        for doc in documents:
            key = doc["id"]
            if key in self.docs:
                raise ValueError("Duplicate document ID")
            self.docs[key] = {k: doc[k] for k in ("id", "language", "text")}
            edge = parse_edge(key, doc["text"])
            if edge:
                self.edges[key] = edge
                self.outgoing[edge.source].append(edge)
                self.nodes.update((edge.source, edge.target))
                if edge.source.level == 0:
                    self.entities[tuple(tokens(edge.source.name))].add(edge.source)
        for edges in self.outgoing.values():
            edges.sort(key=lambda e: e.doc)

    def stats(self):
        return dict(nodes=len(self.nodes), edges=len(self.edges),
                    ignored=len(self.docs)-len(self.edges),
                    **{name: sum(n.level == i for n in self.nodes)
                       for i, name in enumerate(LEVELS)})


def intent(question, aliases):
    """Extract a Union mention and desired administrative level, never a gold node."""
    words = tokens(question)
    markers = set(tokens("union ইউনিয়ন ইউনিয়নটি"))
    target = 2 if set(words).intersection(tokens("district জেলা জেলার জেলায়")) else (
        1 if set(words).intersection(tokens("upazila subdistrict উপজেলা উপজেলার উপজেলায়")) else None)
    end = next((i for i,w in enumerate(words) if w in markers), len(words))
    before = words[:end]
    prefixes = ("which district contains the upazila of", "in which district is",
                "which district does", "what district is", "which district is", "what district does",
                "which upazila is", "what upazila is", "which upazila contains", "which upazila does",
                "in which upazila is", "কোন উপজেলায়", "কোন জেলায়")
    for prefix in prefixes:
        start = tokens(prefix)
        if before[:len(start)] == start:
            before = before[len(start):]
            break
    names = {tuple(before)} if before else set()
    alias = aliases.mapping.get(tuple(before))
    if alias:
        names.add(tuple(alias))
    return target, names
