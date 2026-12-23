import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from experiments import gpu


class GpuTest(TestCase):
    def api(self, vram=1024, done=True):
        self.calls = []

        def respond(req):
            path = req.url.path
            item = dict(name=gpu.MODEL, digest="abc", size=2048, size_vram=vram)
            if path == "/api/version":
                return httpx.Response(200,json={"version":"test"})
            if path == "/api/tags":
                return httpx.Response(200,json={"models":[item]})
            if path == "/api/ps":
                return httpx.Response(200,json={"models":[item] if self.calls else []})
            self.assertEqual(path,"/api/generate")
            self.calls.append(json.loads(req.content))
            return httpx.Response(200,json=dict(response="answer",done=done,
                                                eval_count=4,eval_duration=200000000))
        api = httpx.Client(transport=httpx.MockTransport(respond),base_url=gpu.HOST)
        self.addCleanup(api.close)
        return api

    def test_stream(self):
        api = self.api()
        parts = list(gpu.MetalClient(api,"abc").stream("a\nb"))
        self.assertEqual(parts[0]["token"],"answer")
        self.assertEqual(parts[-1]["usage"]["tokens_s"],20)
        self.assertEqual(self.calls[0]["prompt"],"<|turn>user\na b<turn|>\n<|turn>model\n")
        self.assertTrue(self.calls[0]["raw"])
        self.assertEqual(self.calls[0]["options"]["num_predict"],8)

    def test_reject_fallback(self):
        with self.assertRaisesRegex(RuntimeError,"GPU"):
            list(gpu.MetalClient(self.api(vram=0),"abc").stream("test"))

    def test_other_digest(self):
        with self.assertRaisesRegex(RuntimeError,"GPU"):
            list(gpu.MetalClient(self.api(),"other").stream("test"))

    def test_incomplete(self):
        with self.assertRaisesRegex(RuntimeError,"不完整"):
            list(gpu.MetalClient(self.api(done=False),"abc").stream("test"))

    @patch("experiments.gpu.execute")
    @patch("experiments.gpu.benchmark")
    def test_check_only(self, benchmark, execute):
        with TemporaryDirectory() as tmp, patch.object(gpu,"RUNS",Path(tmp)):
            gpu.launch(self.api(),True)
        benchmark.assert_called_once()
        execute.assert_not_called()
        self.assertEqual(self.calls[-1]["keep_alive"],0)

    @patch("experiments.gpu.execute")
    @patch("experiments.gpu.benchmark",side_effect=RuntimeError("慢"))
    def test_failed_benchmark(self, benchmark, execute):
        with TemporaryDirectory() as tmp, patch.object(gpu,"RUNS",Path(tmp)):
            with self.assertRaisesRegex(RuntimeError,"慢"):
                gpu.launch(self.api(),False)
        execute.assert_not_called()
        self.assertEqual(self.calls[-1]["keep_alive"],0)

    @patch("experiments.gpu.report")
    @patch("experiments.gpu.execute")
    @patch("experiments.gpu.benchmark")
    def test_formal(self, benchmark, execute, report):
        with TemporaryDirectory() as tmp, patch.object(gpu,"RUNS",Path(tmp)):
            gpu.launch(self.api(),False)
        self.assertEqual(execute.call_args.args[:3],(gpu.OUT,"test",gpu.GENERATE))
        self.assertEqual(execute.call_args.kwargs["backend"]["digest"],"abc")
        report.assert_called_once_with(gpu.OUT)
