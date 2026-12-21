from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.generation import ollama

UI = Path(__file__).resolve().parents[1] / "frontend"
app = FastAPI(title="GraphBridge AI", version="0.1.0")


@app.get("/api/health")
def health():
    return {"api": "ready", "ollama": ollama.status(), "model": ollama.MODEL}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(UI / "index.html")


app.mount("/assets", StaticFiles(directory=UI / "dist", check_dir=False))
