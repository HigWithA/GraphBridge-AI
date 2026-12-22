import unittest
from unittest.mock import patch
import httpx

from experiments.run_ablation import Replay
from src.calibration.model import fit, dot, load
from src.calibration.trainer import examples
from src.retrieval.dataset import DATA
from src.retrieval.reranker import rerank
from src.pipeline import run, events
from src.verification.checker import check
from backend.main import app


class Learning(unittest.TestCase):
    def test_training(self):
        pos, neg = [1]*7, [0]*7
        groups = [[(neg,0),(pos,1)]]
        model = fit(groups)
        self.assertEqual(model,fit(groups))
        self.assertEqual(model["pairs"],1)
        for key in ("logistic","hinge"):
            self.assertGreater(dot(model[key],pos),dot(model[key],neg))
        rows = [dict(x=neg,base=.8),dict(x=pos,base=.7)]
        self.assertEqual(rerank(rows,model)[0]["x"],pos)
        self.assertEqual(rerank(rows,model,False,False)[0]["x"],neg)

    def test_split_guard(self):
        with self.assertRaises(ValueError):
            next(examples("test"))
        self.assertEqual(load()["questions"],200)


Q = "Which district does Baramchal Union belong to?"
READY = (DATA/"corpus/geo.jsonl").exists()


@unittest.skipUnless(READY,"prepare Geo data first")
class Verification(unittest.TestCase):
    def answer(self,*drafts,**opts):
        return run(Q,"M5",client=Replay(drafts),**opts)

    def test_repair(self):
        r = self.answer("Moulvibazar District [2]")
        self.assertTrue(r["verification"]["verified"])
        self.assertEqual(r["citations"],[d["id"] for d in r["evidence"]])
        self.assertEqual(r["retry_count"],0)
        self.assertEqual(r["history"][0]["verification"]["reason"],"citation_error")
        self.assertEqual(r["answer"],"Moulvibazar")
        self.assertEqual(self.answer("Moulvibazar [1][8]")["invalid_citations"],[])

    def test_partial_refusal(self):
        self.assertEqual(self.answer("Moulvibazar [2]",correction=False)["answer"],"UNKNOWN")
        self.assertEqual(self.answer("Moulvibazar [2]",verification=False)["answer"],"Moulvibazar")

    def test_retry_bound(self):
        r = self.answer("Fake [1][2]","Still wrong [1][2]")
        self.assertEqual(r["retry_count"],1)
        self.assertFalse(r["verification"]["verified"])
        self.assertEqual(r["answer"],"UNKNOWN")
        r = self.answer("Unrelated","Moulvibazar [1][2]")
        self.assertTrue(r["verification"]["verified"])

    def test_no_raw_token_leak(self):
        stream = list(events(Q,"M5",client=Replay(["Fake","Moulvibazar [1][2]"])))
        self.assertEqual([e["token"] for e in stream if "token" in e],["Moulvibazar [1][2]"])

    def test_tampered_doc(self):
        r = self.answer("Moulvibazar [1][2]")
        r["evidence"][-1]["text"] = "Kulaura Upazila is in Wrong District."
        self.assertFalse(check(r,r["evidence"],r["graph"])["verified"])

    def test_no_evidence(self):
        r = self.answer(docs=[])
        self.assertEqual(r["answer"],"UNKNOWN")
        self.assertEqual(len(r["graph"]["retrieval_attempts"]),2)
        self.assertFalse(r["history"])

    def test_spelling(self):
        q = Q.replace("Baramchal","Baramchxl")
        r = run(q,"M5",retrieve_only=True)
        self.assertEqual(len(r["graph"]["retrieval_attempts"]),2)
        self.assertNotEqual(r["graph"]["effective_question"],q)
        self.assertEqual(r["graph"]["status"],"complete")
        self.assertEqual(run(q,"M4",retrieve_only=True)["graph"]["status"],"no_path")

    def test_conflict(self):
        docs = [dict(id=str(i),text=t,language="en") for i,t in enumerate([
            "Baramchal Union is in Kulaura Upazila.", "Kulaura Upazila is in Moulvibazar District.",
            "Kulaura Upazila is in Other District."])]
        r = self.answer(docs=docs)
        self.assertEqual(r["verification"]["reason"],"conflict")
        self.assertEqual(r["answer"],"UNKNOWN")


@unittest.skipUnless(READY,"prepare Geo data first")
class LearningRoutes(unittest.IsolatedAsyncioTestCase):
    async def test_api(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            for mode in ("M4","M5"):
                resp = await c.post("/api/retrieve",json={"question":Q,"mode":mode})
                self.assertEqual(resp.json()["graph"]["status"],"complete")
            with patch("src.pipeline.OllamaClient",return_value=Replay(["Moulvibazar [2]"])):
                response = await c.post("/api/chat",json={"question":Q,"mode":"M5"})
                self.assertTrue(response.json()["verification"]["verified"])
