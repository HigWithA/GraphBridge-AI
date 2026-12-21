"""Read-only readiness check. Does not perform inference."""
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
