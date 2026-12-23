from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.generation import ollama
from backend.routes import router

UI = Path(__file__).resolve().parents[1] / "frontend"
app = FastAPI(title="GraphBridge AI", version="0.6.0")
app.include_router(router)


@app.get("/api/health")
def health():
    return {"api": "ready", "ollama": ollama.status(), "model": ollama.MODEL}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(UI / "index.html")


app.mount("/assets", StaticFiles(directory=UI / "dist", check_dir=False))


@app.get("/style.css", include_in_schema=False)
def css():
    return FileResponse(UI / "style.css")


@app.get("/api/experiments")
def experiments():
    import json
    files = {"baseline":"baselines/dev", "graph":"graph/dev", "learning":"learning/fewshot",
             "ablation":"learning/ablation", "smoke":"learning/smoke"}
    return {key: json.loads((UI.parent / "results" / (name+".json")).read_text())
            for key,name in files.items()}


@app.get("/api/graph/entity")
def neighbors(q: str):
    from src.graph.knowledge import KnowledgeGraph
    from src.pipeline import retriever
    q = q.strip().casefold()
    if not q or len(q)>120:
        return {"edges":[]}
    engine = retriever()
    if not hasattr(engine,"graph"):
        engine.graph = KnowledgeGraph(engine.docs)
    edges = [e for e in engine.graph.edges.values()
             if q in e.source.name.casefold() or q in e.target.name.casefold()]
    edges.sort(key=lambda e:(q!=e.source.name.casefold(), q!=e.target.name.casefold(),e.doc))
    return {"total":len(edges),"edges":[{"source":e.source.public(),"target":e.target.public(),
            "doc":e.doc} for e in edges[:12]]}
