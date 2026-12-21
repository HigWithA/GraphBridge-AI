"""Optional live generation test. Run as python -m scripts.probe_model."""
import time

import httpx

from src.generation.ollama import HOST, MODEL

if __name__ == "__main__":
    start = time.monotonic()
    try:
        response = httpx.post(
            HOST + "/api/generate",
            json={"model": MODEL, "prompt": "Reply with only the number: 7 + 5 = ?",
                  "stream": False, "options": {"temperature": 0, "num_predict": 32}},
            timeout=180, trust_env=False,
        )
        response.raise_for_status()
        answer = response.json()["response"].strip()
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise SystemExit(f"Ollama 请求失败 ({HOST}, {MODEL}): {exc}") from exc
    print(f"{MODEL} | {time.monotonic() - start:.2f}s | {answer!r}")
    if answer != "12":
        raise SystemExit("模型响应与预期的纯数字 12 不一致")
