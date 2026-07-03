"""Merge claim verdicts back into a redacted / annotated final text.

Three modes:
  STRICT   — ungrounded sentence replaced with [REDACTED]
  ANNOTATE — ungrounded sentence tagged [UNVERIFIED]; grounded sentences
             get [n] citation markers matching an appended source table
  HIDE     — ungrounded sentence dropped entirely (no marker)

Grounded / partial / unverified thresholds are configurable via env.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from sentinel.claim_extractor import Claim, ExtractionResult


MIN_GROUND_SCORE = float(os.getenv("SENTINEL_MIN_GROUND_SCORE", "0.55"))
PARTIAL_GROUND_SCORE = float(os.getenv("SENTINEL_PARTIAL_GROUND_SCORE", "0.30"))


@dataclass
class SentenceReport:
    idx: int
    text: str
    color: str  # "green" | "yellow" | "red" | "gray"
    claims: list[Claim] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)


@dataclass
class SentinelReport:
    mode: str
    redacted: str
    sentences: list[SentenceReport]
    citation_table: list[dict]

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "redacted": self.redacted,
            "sentences": [
                {
                    "idx": s.idx,
                    "text": s.text,
                    "color": s.color,
                    "claims": [
                        {
                            "claim": c.claim,
                            "verdict": c.verdict,
                            "ground_score": c.ground_score,
                            "citations": c.citations,
                        }
                        for c in s.claims
                    ],
                }
                for s in self.sentences
            ],
            "citation_table": self.citation_table,
        }


def _sentence_color(claims: list[Claim]) -> str:
    if not claims:
        return "gray"
    all_ground = all(c.verdict == "grounded" for c in claims)
    any_ground = any(c.verdict == "grounded" for c in claims)
    if all_ground:
        return "green"
    if any_ground:
        return "yellow"
    return "red"


def redact(extraction: ExtractionResult, mode: str) -> SentinelReport:
    """Apply the redaction mode and return the final report."""
    mode = mode.upper()
    if mode not in ("STRICT", "ANNOTATE", "HIDE"):
        raise ValueError(f"Unknown mode: {mode}")

    per_sentence: dict[int, list[Claim]] = {}
    for c in extraction.claims:
        per_sentence.setdefault(c.sentence_idx, []).append(c)

    citation_table: list[dict] = []
    citation_index: dict[str, int] = {}

    def _cite_ref(cite: dict) -> int:
        # Dedup by (source, chunk_id, span) — fall back to text hash
        key = cite.get("source") or cite.get("id") or cite.get("text", "")[:80]
        if key in citation_index:
            return citation_index[key]
        n = len(citation_table) + 1
        citation_index[key] = n
        citation_table.append({"n": n, **cite})
        return n

    redacted_sentences: list[str] = []
    sentence_reports: list[SentenceReport] = []

    for idx, sentence in enumerate(extraction.sentences):
        claims = per_sentence.get(idx, [])
        color = _sentence_color(claims)

        # Build the redacted form
        if not claims:
            # Sentence had no factual claims — pass through in all modes.
            piece = sentence
        elif color == "green":
            # Fully grounded — attach citation markers
            markers: list[str] = []
            for c in claims:
                for cite in c.citations:
                    markers.append(f"[{_cite_ref(cite)}]")
            piece = sentence + (" " + "".join(sorted(set(markers))) if markers else "")
        elif color == "red" and mode == "STRICT":
            piece = "[REDACTED]"
        elif color == "red" and mode == "HIDE":
            piece = ""
        elif color == "red" and mode == "ANNOTATE":
            piece = sentence + " [UNVERIFIED]"
        elif color == "yellow":
            # Partial grounding — always keep, mark PARTIAL, cite what grounded
            markers = []
            for c in claims:
                if c.verdict == "grounded":
                    for cite in c.citations:
                        markers.append(f"[{_cite_ref(cite)}]")
            piece = sentence + " [PARTIAL] " + "".join(sorted(set(markers)))
        else:
            piece = sentence

        if piece:
            redacted_sentences.append(piece)

        # Flatten claim citations back for the per-sentence report
        cites_for_sentence: list[dict] = []
        for c in claims:
            for cite in c.citations:
                cites_for_sentence.append(cite)

        sentence_reports.append(
            SentenceReport(
                idx=idx,
                text=sentence,
                color=color,
                claims=claims,
                citations=cites_for_sentence,
            )
        )

    redacted = " ".join(redacted_sentences).strip()
    return SentinelReport(
        mode=mode,
        redacted=redacted,
        sentences=sentence_reports,
        citation_table=citation_table,
    )
