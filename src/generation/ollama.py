"""Local Ollama generation and diagnostics."""
import os

import httpx

MODEL = os.getenv("GRAPHBRIDGE_MODEL", "gemma4:e4b")
HOST = os.getenv("GRAPHBRIDGE_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def status() -> str:
    try:
        response = httpx.get(f"{HOST}/api/tags", timeout=2, trust_env=False)
        response.raise_for_status()
        models = response.json()["models"]
        if not isinstance(models, list):
            return "offline"
        return "ready" if any(m["name"] == MODEL for m in models) else "missing"
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return "offline"


def models():
    response = httpx.get(f"{HOST}/api/tags", timeout=5, trust_env=False)
    response.raise_for_status()
    return [m["name"] for m in response.json()["models"]]


class OllamaClient:
    def __init__(self, model=MODEL, temperature=0, timeout=180, retries=1):
        self.model, self.temperature = model, temperature
        self.timeout, self.retries = timeout, retries

    def stream(self, prompt, system=""):
        import json
        import time
        body = {"model": self.model, "prompt": prompt, "system": system, "stream": True,
                "think": False, "options": {"temperature": self.temperature,
                "seed": 57, "num_predict": 96, "num_ctx": 4096}}
        for attempt in range(self.retries + 1):
            sent = False
            try:
                with httpx.stream("POST", HOST+"/api/generate", json=body,
                                  timeout=self.timeout, trust_env=False) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if not line.strip():
                            continue
                        event = json.loads(line)
                        if event.get("error"):
                            raise RuntimeError(event["error"])
                        if event.get("response"):
                            sent = True
                            yield {"token": event["response"]}
                        if event.get("done"):
                            yield {"usage": {k: event.get(k) for k in
                                   ("prompt_eval_count", "eval_count", "total_duration", "done_reason")}}
                            return
                    raise RuntimeError("Ollama stream ended without a done event")
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                if sent or attempt >= self.retries or (
                        isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500):
                    raise
                time.sleep(0.25 * (attempt+1))

    def generate(self, prompt, system=""):
        chunks = list(self.stream(prompt, system))
        return {"raw": "".join(x.get("token","") for x in chunks), "usage": chunks[-1]["usage"]}
