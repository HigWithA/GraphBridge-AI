import json
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.generation import ollama
from src.pipeline import run, events

router = APIRouter(prefix="/api")
ERRORS = (httpx.HTTPError, OSError, RuntimeError, ValueError, ImportError, KeyError)


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=1500)
    mode: Literal["M0", "M1", "M2", "M3", "M4", "M5"] = "M2"
    corpus: Literal["geo", "xquad"] = "geo"
    k: int = Field(5, ge=1, le=10)
    encoder: Literal["concept", "e5"] = "concept"
    aliases: bool = True
    model: str | None = Field(None, max_length=150)
    algorithm: Literal["bfs", "dijkstra", "astar"] = "astar"
    budget: int = Field(32, ge=1, le=256)

    @model_validator(mode="after")
    def check_graph(self):
        if self.mode in ("M3","M4","M5") and self.corpus != "geo":
            raise ValueError("Graph search requires the geo corpus")
        return self


def attempt(fn, **kwargs):
    try:
        return fn(**kwargs)
    except ERRORS as exc:
        raise HTTPException(503, detail=str(exc)) from exc


def options(req: Request, generate=True):
    params = req.model_dump(exclude={"model"})
    if generate and req.model:
        if req.model != ollama.MODEL and req.model not in attempt(ollama.models):
            raise HTTPException(422, detail="Unknown local model")
        params["client"] = ollama.OllamaClient(model=req.model)
    return params


@router.get("/models")
def models():
    return {"models": attempt(ollama.models), "default": ollama.MODEL}


@router.post("/retrieve")
def retrieve(req: Request):
    return attempt(run, **options(req, False), retrieve_only=True)


@router.post("/chat")
def chat(req: Request):
    return attempt(run, **options(req))


@router.post("/chat/stream")
def stream(req: Request):
    params = options(req)
    def lines():
        try:
            for event in events(**params):
                yield json.dumps(event, ensure_ascii=False)+"\n"
        except ERRORS as exc:
            yield json.dumps({"error": str(exc)})+"\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson")
