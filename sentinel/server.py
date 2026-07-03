"""FastAPI server exposing Sentinel's /wrap endpoint + a raw-vs-Sentinel demo UI.

Endpoints:
  GET  /              — demo UI (side-by-side raw LLM vs Sentinel)
  POST /wrap          — JSON {text: str, mode?: "STRICT"|"ANNOTATE"|"HIDE"} → SentinelReport
  POST /raw           — JSON {question: str} → raw Bedrock Opus 4.7 answer (unfiltered)
  POST /answer        — JSON {question: str, mode?: str} → raw answer + Sentinel report side-by-side

Run:
    python -m sentinel.server
    → http://localhost:7311
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import boto3
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from sentinel.core import SentinelPipeline

load_dotenv()

app = FastAPI(title="Anti-Hallucination Sentinel")

STATIC_DIR = Path(__file__).parent / "webui" / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class WrapRequest(BaseModel):
    text: str
    mode: str | None = None


class AnswerRequest(BaseModel):
    question: str
    mode: str | None = None


class RawRequest(BaseModel):
    question: str


def _bedrock_answer(question: str) -> str:
    """Ask Bedrock Opus 4.7 the question raw — no grounding, no system prompt."""
    client = boto3.client(
        "bedrock-runtime", region_name=os.getenv("AWS_REGION", "ap-south-1")
    )
    resp = client.invoke_model(
        modelId=os.getenv("BEDROCK_MODEL", "global.anthropic.claude-opus-4-7"),
        body=json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 900,
                "messages": [{"role": "user", "content": question}],
                # No `temperature` — Bedrock Opus 4.7 rejects it.
            }
        ),
    )
    raw = json.loads(resp["body"].read().decode("utf-8"))
    content_blocks = raw.get("content", [])
    return "".join(b.get("text", "") for b in content_blocks if b.get("type") == "text")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/wrap")
async def wrap(req: WrapRequest) -> JSONResponse:
    pipeline = SentinelPipeline(mode=(req.mode or os.getenv("SENTINEL_MODE", "ANNOTATE")))
    report = await pipeline.verify_text(req.text)
    return JSONResponse(report.to_dict())


@app.post("/raw")
async def raw(req: RawRequest) -> JSONResponse:
    text = _bedrock_answer(req.question)
    return JSONResponse({"answer": text})


@app.post("/answer")
async def answer(req: AnswerRequest) -> JSONResponse:
    raw_text = _bedrock_answer(req.question)
    pipeline = SentinelPipeline(mode=(req.mode or os.getenv("SENTINEL_MODE", "ANNOTATE")))
    report = await pipeline.verify_text(raw_text)
    return JSONResponse({"raw": raw_text, "sentinel": report.to_dict()})


def main() -> None:
    uvicorn.run(
        "sentinel.server:app",
        host="127.0.0.1",
        port=int(os.getenv("SENTINEL_PORT", "7311")),
        reload=False,
    )


if __name__ == "__main__":
    main()
