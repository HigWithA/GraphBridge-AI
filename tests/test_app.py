import unittest
from unittest.mock import patch

import httpx

from backend.main import app
from src.generation import ollama


class TestApp(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def test_ui(self):
        self.assertIn("GraphBridge", (await self.client.get("/")).text)
        for asset in ("main.js", "status.js"):
            self.assertEqual((await self.client.get("/assets/" + asset)).status_code, 200)

    async def test_api_spec(self):
        self.assertIn("/api/health", (await self.client.get("/openapi.json")).json()["paths"])

    @patch("src.generation.ollama.httpx.get")
    async def test_model_list(self, get):
        for payload, expected in [
            ({"models": [{"name": ollama.MODEL}]}, "ready"),
            ({"models": []}, "missing"),
            ({"error": "failed"}, "offline"),
        ]:
            with self.subTest(payload=payload):
                get.return_value = httpx.Response(
                    200, json=payload, request=httpx.Request("GET", ollama.HOST)
                )
                self.assertEqual((await self.client.get("/api/health")).json()["ollama"], expected)

    @patch("src.generation.ollama.httpx.get", side_effect=httpx.ConnectError("offline"))
    async def test_api_survives_outage(self, get):
        self.assertEqual((await self.client.get("/api/health")).json(),
                         {"api": "ready", "ollama": "offline", "model": ollama.MODEL})
