import unittest
from unittest.mock import Mock

import httpx

from backend.main import app
from src.graph.knowledge import KnowledgeGraph
from src.graph.search import search
from src.pipeline import run
from src.retrieval.dataset import DATA, read, public_input
from src.retrieval.tokenizer import Aliases


def doc(key, text):
    return {"id":key, "language":"en", "text":text}


A = doc("a","Amber Union is in River Upazila.")
B = doc("b","River Upazila is in Green District.")
C = doc("c","River Upazila is in Blue District.")
D = doc("d","North Amber Union is in River Upazila.")
Q = "Which district does Amber Union belong to?"


class GraphTests(unittest.TestCase):
    def find(self, docs, **options):
        return search(KnowledgeGraph(docs),Q,Aliases([]),docs,**options)

    def test_three_strategies(self):
        for method in ("bfs","dijkstra","astar"):
            hits, info = self.find([D,A,B], algorithm=method)
            self.assertEqual([x["id"] for x in hits],["a","b"])
            self.assertEqual(info["paths"][0]["nodes"][-1]["name"],"Green")
            self.assertEqual(info["trace"][-1]["h"],0)
            self.assertEqual(info["status"],"complete")

    def test_equal_names_different_types(self):
        graph = KnowledgeGraph([doc("x","River Union is in River Upazila."),B])
        self.assertEqual(len(graph.nodes),3)

    def test_budget(self):
        hits, info = self.find([A,B],budget=2)
        self.assertEqual(hits,[])
        self.assertEqual(info["status"],"budget_exhausted")
        self.assertEqual(info["popped"],2)

    def test_wrong_root(self):
        self.assertEqual(self.find([D,B])[1]["status"],"no_path")

    def test_hidden_and_conflicting(self):
        self.assertEqual(self.find([A])[1]["status"],"no_path")
        self.assertEqual(self.find([B])[1]["status"],"no_path")
        hits, info = self.find([A,B,C])
        self.assertEqual(info["status"],"conflict")
        self.assertEqual(len(hits),3)
        self.assertEqual(len(info["paths"]),2)
        self.assertEqual(self.find([A,B,C],k=2)[0],[])

    def test_ambiguous_first_edge(self):
        other = doc("e","Amber Union is in Coast Upazila.")
        hits, info = self.find([A,B,other])
        self.assertEqual(info["status"],"conflict")
        self.assertEqual({h["id"] for h in hits},{"a","e"})

    def test_no_partial_path(self):
        self.assertEqual(self.find([A,B],k=1)[1]["status"],"insufficient_k")

    def test_unrecognized(self):
        self.assertEqual(KnowledgeGraph([doc("x","No triple.")]).stats()["ignored"],1)

    def test_geo_only(self):
        with self.assertRaises(ValueError):
            run(Q,"M3",corpus="xquad")

    @unittest.skipUnless((DATA/"corpus/geo.jsonl").exists(),"requires local corpus")
    def test_per_question_view_and_refusal(self):
        fake = Mock()
        fake.model = "test"
        fake.stream.return_value = [{"token":"Green [1][2]"},{"usage":{}}]
        result = run(Q,"M3",docs=[A,B],client=fake)
        self.assertEqual(result["citations"],["a","b"])
        for docs in ([A], [B], [A,B,C], []):
            result = run(Q,"M3",docs=docs,client=fake)
            self.assertEqual(result["answer"],"UNKNOWN")
        fake.stream.assert_called_once()

    @unittest.skipUnless((DATA/"pilot/processed/train.jsonl").exists(),"requires pilot")
    def test_pilot(self):
        corpus = read(DATA/"corpus/geo.jsonl")
        for row in read(DATA/"pilot/processed/train.jsonl"):
            query, visible = public_input(row,corpus)
            result = run(query["question"],"M3",docs=visible,retrieve_only=True)
            if row["answerable"]:
                self.assertEqual([d["id"] for d in result["evidence"]], row["evidence_ids"])
            else:
                expected = "conflict" if row["case"] == "conflict" else "no_path"
                self.assertEqual(result["graph"]["status"], expected)


class GraphAPI(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless((DATA/"corpus/geo.jsonl").exists(),"requires local corpus")
    async def test_route(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            body = dict(question="Which district does Baramchal Union belong to?",mode="M3")
            response = await c.post("/api/retrieve",json=body)
            self.assertEqual(response.json()["graph"]["status"],"complete")
            for params in ({"corpus":"xquad"},{"budget":0},{"algorithm":"bogus"}):
                self.assertEqual((await c.post("/api/retrieve",json=body|params)).status_code,422)
