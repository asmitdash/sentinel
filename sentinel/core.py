"""Sentinel pipeline: LLM response → claims → per-claim recall → redacted output.

Entry point: `SentinelPipeline.verify_text(text)` returns a SentinelReport.
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass

from dotenv import load_dotenv

from sentinel.claim_extractor import Claim, ExtractionResult, extract_claims
from sentinel.cognee_client import CogneeClient
from sentinel.redactor import (
    MIN_GROUND_SCORE,
    PARTIAL_GROUND_SCORE,
    SentinelReport,
    redact,
)

load_dotenv()


@dataclass
class SentinelPipeline:
    dataset: str = os.getenv("SENTINEL_DATASET", "sentinel_demo")
    mode: str = os.getenv("SENTINEL_MODE", "ANNOTATE")
    max_concurrent_recalls: int = 8

    async def verify_text(self, text: str) -> SentinelReport:
        extraction = await asyncio.get_event_loop().run_in_executor(
            None, extract_claims, text
        )
        if not extraction.claims:
            return redact(extraction, self.mode)

        semaphore = asyncio.Semaphore(self.max_concurrent_recalls)

        async with CogneeClient() as client:

            async def _ground_one(c: Claim) -> None:
                async with semaphore:
                    try:
                        hits = await client.recall(
                            c.claim,
                            datasets=[self.dataset],
                            search_type="GRAPH_COMPLETION",
                            top_k=5,
                            include_references=True,
                        )
                    except Exception:
                        c.verdict = "unverified"
                        c.ground_score = 0.0
                        c.citations = []
                        return

                    citations, score = _score_hits(hits, c.claim)
                    c.ground_score = score
                    c.citations = citations
                    if score >= MIN_GROUND_SCORE:
                        c.verdict = "grounded"
                    elif score >= PARTIAL_GROUND_SCORE:
                        c.verdict = "grounded"  # yellow-eligible; sentence-level colouring is what matters
                    else:
                        c.verdict = "unverified"

            await asyncio.gather(*(_ground_one(c) for c in extraction.claims))

        return redact(extraction, self.mode)


def _score_hits(hits: list[dict], claim: str) -> tuple[list[dict], float]:
    """Turn a recall response into (citations, ground_score in [0,1]).

    Heuristic: `graph` scope hits with high overlap between claim tokens
    and hit text push the score up. `session` hits contribute half-weight.
    """
    claim_tokens = _tokens(claim)
    if not claim_tokens:
        return [], 0.0

    best_overlap = 0.0
    citations: list[dict] = []

    for hit in hits or []:
        # Cognee's RecallResponse is a discriminated union — pull `content`
        # regardless of subtype. include_references=True attaches a
        # `references` list of {source, chunk_id, span, ...}.
        text_blob = _hit_text(hit)
        if not text_blob:
            continue

        overlap = len(claim_tokens & _tokens(text_blob)) / max(len(claim_tokens), 1)
        source = hit.get("source", "graph")
        weight = 1.0 if source == "graph" else 0.5
        contribution = overlap * weight
        best_overlap = max(best_overlap, contribution)

        # Only surface citations that pass a soft floor to avoid noise
        if contribution >= 0.15:
            refs = hit.get("references") or []
            if refs:
                for r in refs[:3]:
                    citations.append({"source": r.get("source") or source, "text": (r.get("content") or text_blob)[:220]})
            else:
                citations.append({"source": source, "text": text_blob[:220]})

    return citations, min(best_overlap, 1.0)


def _hit_text(hit: dict) -> str:
    for key in ("content", "answer", "text", "chunk"):
        v = hit.get(key)
        if isinstance(v, str) and v.strip():
            return v
        if isinstance(v, dict):
            inner = v.get("text") or v.get("content")
            if isinstance(inner, str) and inner.strip():
                return inner
    return ""


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in _WORD_RE.findall(text) if len(t) > 2}


import re  # noqa: E402

_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
