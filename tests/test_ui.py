import unittest
from unittest.mock import patch
import httpx
from backend.main import app
from src.retrieval.dataset import DATA


class WorkspaceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def test_static(self):
        for path in ("/style.css","/assets/api.js","/assets/visual.js","/assets/art.js"):
            self.assertEqual((await self.client.get(path)).status_code,200)

    async def test_summary(self):
        data = (await self.client.get("/api/experiments")).json()
        self.assertEqual(data["ablation"]["M5"]["chain@5"]["n"],45)
        self.assertEqual(data["learning"]["n"],85)
        self.assertNotIn("predictions", data)

    @unittest.skipUnless((DATA/"corpus/geo.jsonl").exists(),"prepare Geo first")
    async def test_entity(self):
        data = (await self.client.get("/api/graph/entity",params={"q":"Kulaura"})).json()
        self.assertTrue(0<len(data["edges"])<=12)
        self.assertIn("Moulvibazar",[e["target"]["name"] for e in data["edges"]])

    @patch("backend.routes.ollama.models",return_value=["local:a"])
    async def test_local_model_only(self,mock):
        body = dict(question="Q",mode="M0",model="unknown")
        self.assertEqual((await self.client.post("/api/chat",json=body)).status_code,422)
        self.assertEqual((await self.client.post("/api/retrieve",json=body)).status_code,200)
