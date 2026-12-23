"""GPU-only formal run on local Ollama. The Web app keeps its own chat settings."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
from statistics import mean
import subprocess
import time

import httpx

from experiments.formal import GENERATE, ROOT, execute
from experiments.report import report
from src.evaluation.metrics import evaluate
from src.pipeline import run
from src.retrieval.dataset import DATA, public_input, read

RUNS = ROOT / "results/runs"
OUT = RUNS / "formal-gpu-7"
MODEL = "gemma4:e4b"
OPTIONS = dict(temperature=0, seed=57, num_ctx=1024, num_predict=8, num_batch=256)
HOST = "http://127.0.0.1:11434"


def payload(prompt):
    text = prompt.replace("\n", " ")
    return dict(model=MODEL, prompt=f"<|turn>user\n{text}<turn|>\n<|turn>model\n",
                raw=True, stream=True, keep_alive="15m", options=OPTIONS)


def device(api, digest):
    response = api.get("/api/ps")
    response.raise_for_status()
    for item in response.json()["models"]:
        if item.get("digest") == digest and item.get("size_vram", 0) > 0:
            return {k:item.get(k) for k in ("size_vram","size","context_length")}
    raise RuntimeError("未检测到目标模型使用 GPU，已阻止纯 CPU 结果写入 GPU 实验。")


class MetalClient:
    model = MODEL

    def __init__(self, api, digest):
        self.api, self.digest = api, digest

    def stream(self, prompt):
        start = time.perf_counter()
        first = None
        with self.api.stream("POST", "/api/generate", json=payload(prompt)) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if event.get("error"):
                    raise RuntimeError(event["error"])
                if event.get("response"):
                    if first is None:
                        first = time.perf_counter()-start
                    yield {"token":event["response"].replace("\n"," ")}
                if event.get("done"):
                    usage = {k:event.get(k) for k in ("eval_count","eval_duration","prompt_eval_count",
                                                      "total_duration","load_duration","done_reason")}
                    duration = usage["eval_duration"]
                    speed = (usage["eval_count"] or 0)*1e9/duration if duration else None
                    usage.update(first_token_s=first, tokens_s=speed, **device(self.api,self.digest))
                    yield {"usage":usage}
                    return
        raise RuntimeError("Ollama 响应不完整")


@contextmanager
def service():
    # Reuse the user's local service. Only shut down a server we started.
    server = None
    with httpx.Client(base_url=HOST, trust_env=False, timeout=180) as api:
        try:
            try:
                api.get("/api/version",timeout=3).raise_for_status()
            except httpx.ConnectError as exc:
                if "permitted" in str(exc) or "denied" in str(exc):
                    raise RuntimeError("此环境无法访问本机端口，请在 Mac 项目终端运行 sh scripts/gpu.sh") from exc
                with (RUNS/"gpu-server.log").open("a") as log:
                    server = subprocess.Popen(["/usr/bin/arch","-arm64",
                        "/Applications/Ollama.app/Contents/Resources/ollama","serve"],
                        env={**os.environ,"OLLAMA_HOST":"127.0.0.1:11434",
                             "OLLAMA_NUM_PARALLEL":"1"},stdout=log,stderr=log)
                for _ in range(60):
                    if server.poll() is not None:
                        raise RuntimeError("服务启动失败，查看 results/runs/gpu-server.log")
                    try:
                        api.get("/api/version",timeout=2).raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(.5)
                else:
                    raise RuntimeError("Ollama 启动超时")
            yield api
        finally:
            if server and server.poll() is None:
                server.terminate()
                server.wait(timeout=15)


def benchmark(client, path):
    rows = read(DATA/"processed/dev.jsonl")[:2]
    corpus = read(DATA/"corpus/geo.jsonl")
    baseline = ROOT/".local/bench7.out"
    cpu = {}
    if baseline.exists():
        for line in baseline.read_text().splitlines():
            mode,key,seconds,answer = line.split(maxsplit=3)
            cpu[key,mode] = float(seconds),answer
    samples = []
    for i,q in enumerate(rows):
        query,docs = public_input(q,corpus)
        for mode in (["M0","M1","M2","M3","M4","M5"] if not i else ["M0","M1","M2","M3"]):
            result = run(query["question"],mode,client=client,
                         docs=docs if q["exclude"] or q["inject"] else None)
            sample = dict(id=q["id"],mode=mode,seconds=result["elapsed_s"],answer=result["answer"],
                          accuracy=evaluate(q,result)["accuracy"],usage=result["usage"])
            if (q["id"],mode) in cpu:
                seconds,answer = cpu[q["id"],mode]
                sample.update(cpu_s=seconds,cpu_accuracy=evaluate(q,dict(result,answer=answer))["accuracy"])
            samples.append(sample)
            print(f"dev {mode}  {result['elapsed_s']:.2f}s  {result['answer']}")
    path.write_text(json.dumps(samples,ensure_ascii=False,indent=2))
    speed = [s["usage"]["tokens_s"] for s in samples if s["usage"].get("tokens_s")]
    if speed:
        print(f"平均解码速度 {mean(speed):.1f} token/s")
    if all("cpu_s" in s for s in samples):
        elapsed = sum(s["seconds"] for s in samples)
        old = sum(s["cpu_s"] for s in samples)
        correct = sum(s["accuracy"] for s in samples)
        prior = sum(s["cpu_accuracy"] for s in samples)
        print(f"同一组开发题 × 模式，CPU {old:.1f}s，GPU {elapsed:.1f}s，命中 {prior}/10 → {correct}/10")
        if elapsed >= old or correct < prior:
            raise RuntimeError("测速未通过，保留开发集记录，未启动正式测试。")


def launch(api, check_only):
    version = api.get("/api/version").json()["version"]
    info = next((m for m in api.get("/api/tags").json()["models"] if m["name"]==MODEL),None)
    if not info:
        raise RuntimeError("本机未找到 "+MODEL)
    digest = info["digest"]
    cpu_meta = RUNS/"formal-direct-7/manifest.json"
    if cpu_meta.exists():
        manifest = Path.home()/".ollama/models/manifests/registry.ollama.ai/library/gemma4/e4b"
        raw = manifest.read_bytes()
        weights = json.loads(cpu_meta.read_text())["spec"]["backend"]["weights"]
        if (hashlib.sha256(raw).hexdigest()!=digest.removeprefix("sha256:") or
            not any(layer["digest"].replace(":","-")==weights for layer in json.loads(raw)["layers"])):
            raise RuntimeError("Ollama 模型与 CPU 归档不匹配，停止切换")
    existing = any(m["digest"]==digest for m in api.get("/api/ps").json()["models"])
    client = MetalClient(api,digest)
    spec = dict(model=MODEL,ollama=version,digest=digest,options=OPTIONS,backend="ollama-gpu",
                runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    print("正在加载", MODEL, info.get("details",{}).get("quantization_level"), "Ollama",version)
    try:
        warm = list(client.stream("Reply only OK."))[-1]["usage"]
        print(f"GPU 分配 {warm['size_vram']/2**30:.2f} GiB，模型占用 {warm['size']/2**30:.2f} GiB")
        benchmark(client,RUNS/f"gpu-dev-{time.time_ns()}.json")
        if not check_only:
            execute(OUT,"test",GENERATE,client,backend=spec)
            report(OUT)
            print("已完成，结果目录", OUT)
    finally:
        if not existing and "warm" in locals():
            api.post("/api/generate",json={"model":MODEL,"keep_alive":0},timeout=20).raise_for_status()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true",help="只跑开发集测速")
    args = parser.parse_args()
    if platform.machine()!="arm64" or platform.system()!="Darwin":
        raise SystemExit("请使用 Apple Silicon Mac 的原生 Python")
    RUNS.mkdir(parents=True,exist_ok=True)
    with (RUNS/".gpu.lock").open("a") as lock, service() as api:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cpu = RUNS/"formal-direct-7/.lock"
        if cpu.exists():
            with cpu.open("a") as guard:
                fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
                launch(api,args.check)
        else:
            launch(api,args.check)


if __name__=="__main__":
    try:
        main()
    except BlockingIOError:
        raise SystemExit("CPU 或 GPU 实验正在运行，请勿并行启动。")
    except (RuntimeError,httpx.HTTPError,ValueError) as exc:
        raise SystemExit(str(exc))
    except KeyboardInterrupt:
        raise SystemExit("已暂停，重复相同命令可续跑。")
