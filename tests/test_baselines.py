import json
import unittest
from unittest.mock import patch, MagicMock

import httpx

from backend.main import app
from src.evaluation.metrics import evaluate, summarize, f1
from src.generation.ollama import OllamaClient
from src.pipeline import parse, run
from src.retrieval.bm25 import BM25
from src.retrieval.hybrid import fuse, rank, Retriever
from src.retrieval.tokenizer import tokens, Aliases
from src.retrieval.vector_store import Cosine
from src.retrieval.dataset import DATA


class RetrievalTests(unittest.TestCase):
    def test_language(self):
        self.assertEqual(tokens("ঢাকা ১৯৫৮!"), ["ঢাকা", "1958"])
        aliases = Aliases([{"bn":"নতুন নগর","en":"New Town"},{"bn":"নগর","en":"Town"}])
        self.assertEqual(aliases.expand(tokens("নতুন নগর")), ["নতুন","নগর","new","town"])

    def test_bm25(self):
        bm = BM25({"a":["x","x"], "b":["x","y"]})
        self.assertEqual(rank(bm.scores(["x"]),2), ["a","b"])
        self.assertFalse(bm.scores(["z"]))

    def test_vectors(self):
        index = Cosine({"a":["district"],"b":["union"]})
        self.assertAlmostEqual(index.scores(["জেলা"])["a"], 1)
        self.assertEqual(rank(fuse(["b","a"],["c","a"]),1), ["a"])

    @unittest.skipUnless((DATA/"corpus/geo.jsonl").exists(), "requires prepared corpus")
    def test_visible(self):
        engine = Retriever()
        q = "কুশখালী ইউনিয়নটি কোন উপজেলায় অবস্থিত?"
        top = engine.search(q)[0]
        self.assertIn("Kuskhali", top["text"])
        self.assertTrue(all(d["language"] == "bn" for d in engine.search(q,"M1")))
        self.assertEqual(engine.search(q,docs=[]), [])
        altered = [x for x in engine.docs if x["id"] != top["id"]]
        self.assertNotIn(top["id"], [x["id"] for x in engine.search(q,docs=altered)])
        self.assertEqual(top, engine.search(q)[0])

    def test_citation(self):
        r = parse("Dhaka [1][3]", [{"id":"a"}])
        self.assertEqual(r["answer"], "Dhaka")
        self.assertEqual(r["citations"], ["a"])
        self.assertEqual(r["invalid_citations"], [3])
        with self.assertRaises(ValueError):
            parse("  ", [])

    def test_metrics(self):
        q = dict(evidence_ids=["a","b"], answerable=True, hop_count=2, answers=["Dhaka"])
        r = dict(answer="UNKNOWN", mode="M2", evidence=[{"id":"b"}])
        m = evaluate(q,r)
        self.assertEqual(m["recall@5"],0.5)
        self.assertEqual(m["chain@5"],0)
        self.assertIsNone(summarize([{"metrics":m}])["conditional_wrong_assertion"]["value"])
        self.assertAlmostEqual(f1("Satkhira Sadar","Satkhira"),2/3)
        q.update(answerable=False,answers=[],evidence_ids=[])
        self.assertEqual(evaluate(q,r)["accuracy"],1)
        self.assertEqual(evaluate(q,dict(r,answer="Guess"))["wrong_assertion"],1)

    @patch("src.generation.ollama.httpx.stream")
    def test_retry(self, stream):
        cm = MagicMock()
        cm.__enter__.return_value.iter_lines.return_value = [
            '{"response":"A","done":false}', '{"done":true,"eval_count":1}']
        stream.side_effect = [httpx.ConnectError("failed"), cm]
        self.assertEqual(OllamaClient().generate("Q")["raw"],"A")
        self.assertEqual(stream.call_count,2)

    @patch("src.generation.ollama.httpx.stream")
    def test_no_partial_retry(self, stream):
        def lines():
            yield '{"response":"a"}'
            raise httpx.ReadTimeout("timeout")
        stream.return_value.__enter__.return_value.iter_lines.return_value = lines()
        with self.assertRaises(httpx.ReadTimeout):
            OllamaClient().generate("Q")
        self.assertEqual(stream.call_count,1)


class Routes(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    @patch.object(OllamaClient,"stream")
    async def test_chat(self, mock):
        mock.return_value = [{"token":"Dha"},{"token":"ka"},{"usage":{"eval_count":2}}]
        body = {"mode":"M0","question":"Capital?"}
        r = await self.client.post("/api/chat",json=body)
        self.assertEqual(r.json()["answer"],"Dhaka")
        r = await self.client.post("/api/chat/stream",json=body)
        events = [json.loads(line) for line in r.text.splitlines()]
        self.assertEqual(events[-1]["result"]["usage"]["eval_count"],2)
        self.assertEqual(events[0]["retrieval"]["evidence"],[])

    @patch("backend.routes.ollama.models",return_value=["gemma4:e4b"])
    async def test_models_and_validation(self, mock):
        self.assertEqual((await self.client.get("/api/models")).json()["models"],["gemma4:e4b"])
        self.assertEqual((await self.client.post("/api/chat",json={"question":" "})).status_code,422)
        r = await self.client.post("/api/retrieve",json={"question":"Q","mode":"M0"})
        self.assertEqual(r.json()["evidence"],[])

    @patch.object(OllamaClient,"stream",side_effect=httpx.ConnectError("offline"))
    async def test_offline(self, mock):
        r = await self.client.post("/api/chat",json={"question":"Q","mode":"M0"})
        self.assertEqual(r.status_code,503)

    @unittest.skipUnless((DATA/"corpus/geo.jsonl").exists(), "requires prepared corpus")
    @patch.object(OllamaClient, "stream")
    async def test_rag_route(self, mock):
        mock.return_value = [{"token":"Satkhira Sadar [1]"}, {"usage":{}}]
        body = {"question":"কুশখালী ইউনিয়নটি কোন উপজেলায় অবস্থিত?", "mode":"M2"}
        r = (await self.client.post("/api/chat",json=body)).json()
        self.assertEqual(r["citations"], [r["evidence"][0]["id"]])
        self.assertIn("Kuskhali", mock.call_args.args[0])
        self.assertNotIn("reference_chain", mock.call_args.args[0])


class AdditionalTests(unittest.TestCase):
    @unittest.skipUnless((DATA/"corpus/xquad.jsonl").exists(), "requires prepared corpus")
    def test_english_passage(self):
        result = run("How many points did the Panthers defense surrender?",
                     corpus="xquad", retrieve_only=True)
        self.assertIn("308 points", result["evidence"][0]["text"])

    def test_deny_test_split(self):
        from experiments.run_baselines import experiment
        with self.assertRaises(ValueError):
            experiment("test")
