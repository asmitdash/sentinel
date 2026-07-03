"""Split an LLM response into individual factual claims via Bedrock Opus 4.7.

One Bedrock call per response. The output is a list of {claim, sentence,
sentence_idx} tuples so the redactor can put the claims back in place
after grounding.

Non-factual sentences (greetings, hedging, questions, filler) are kept
in the sentence stream but produce zero claims — grounding those makes
no sense.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

import boto3
from dotenv import load_dotenv

load_dotenv()

BEDROCK_MODEL = os.getenv("BEDROCK_MODEL", "global.anthropic.claude-opus-4-7")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

_SENTENCE_SPLIT = re.compile(r"(?<=[\.\?!])\s+(?=[A-Z0-9])")

_SYSTEM = """
You are a claim-extraction service. Given a passage, list every discrete
FACTUAL claim it makes — one per line. A factual claim is a statement
that could be verified against an external source.

Rules:
- Skip questions, hedges ("maybe", "I think"), greetings, and generic filler.
- Split conjunctions ("X is Y and Z is W" → two claims).
- Keep each claim short and self-contained. Substitute pronouns with the
  entity they refer to when it's clear from prior sentences.
- If the passage contains a numeric or named value (dates, versions,
  people, laws, IDs), each such value's claim is its own line.

Output STRICT JSON: {"claims": [{"claim": str, "sentence_idx": int}, ...]}.
`sentence_idx` is the 0-indexed sentence the claim came from — use the
sentence list provided in the user turn.
""".strip()


@dataclass
class Claim:
    claim: str
    sentence_idx: int
    verdict: str = "pending"  # "grounded" | "unverified" | "pending"
    ground_score: float = 0.0
    citations: list[dict] = field(default_factory=list)


@dataclass
class ExtractionResult:
    sentences: list[str]
    claims: list[Claim]


def _split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    # Preserve numbered / bulleted structure — split within each line.
    out: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = _SENTENCE_SPLIT.split(line)
        out.extend(p.strip() for p in parts if p.strip())
    return out


def _bedrock_client():
    return boto3.client("bedrock-runtime", region_name=AWS_REGION)


def extract_claims(passage: str) -> ExtractionResult:
    """Call Bedrock Opus 4.7 to split the passage into structured claims."""
    sentences = _split_sentences(passage)
    if not sentences:
        return ExtractionResult(sentences=[], claims=[])

    user_msg = json.dumps({"sentences": sentences}, ensure_ascii=False)

    client = _bedrock_client()
    resp = client.invoke_model(
        modelId=BEDROCK_MODEL,
        body=json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 4000,
                "system": _SYSTEM,
                "messages": [{"role": "user", "content": user_msg}],
                # NOTE: no `temperature` — Opus 4.7 on Bedrock rejects it.
            }
        ),
    )
    raw = json.loads(resp["body"].read().decode("utf-8"))
    content_blocks = raw.get("content", [])
    text_out = "".join(b.get("text", "") for b in content_blocks if b.get("type") == "text")

    parsed = _extract_json(text_out)
    claims_out: list[Claim] = []
    for c in parsed.get("claims", []):
        idx = int(c.get("sentence_idx", 0))
        idx = max(0, min(idx, len(sentences) - 1))
        claims_out.append(Claim(claim=c["claim"], sentence_idx=idx))

    return ExtractionResult(sentences=sentences, claims=claims_out)


def _extract_json(text: str) -> dict:
    """Salvage a JSON object out of a Bedrock text response."""
    text = text.strip()
    # Fast path: entire response is JSON
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try to peel a ```json code fence
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        try:
            return json.loads(fenced.group(1))
        except json.JSONDecodeError:
            pass
    # Last-ditch: first-brace-to-matching-brace
    brace_start = text.find("{")
    if brace_start >= 0:
        try:
            return json.loads(text[brace_start:])
        except json.JSONDecodeError:
            pass
    return {"claims": []}
