"""Drop-in wrapper for `openai`, `anthropic`, and Bedrock InvokeModel calls.

    from sentinel.wrap import sentinel_wrap

    async def ask(question: str) -> str:
        raw = await some_llm_call(question)
        report = await sentinel_wrap(raw)   # SentinelReport
        return report.redacted

Or synchronous, for simple scripts:

    from sentinel.wrap import verify_sync
    report = verify_sync("some LLM response …")
    print(report.redacted)
"""

from __future__ import annotations

import asyncio
import os

from sentinel.core import SentinelPipeline
from sentinel.redactor import SentinelReport


async def sentinel_wrap(
    text: str,
    *,
    dataset: str | None = None,
    mode: str | None = None,
) -> SentinelReport:
    pipeline = SentinelPipeline(
        dataset=dataset or os.getenv("SENTINEL_DATASET", "sentinel_demo"),
        mode=(mode or os.getenv("SENTINEL_MODE", "ANNOTATE")),
    )
    return await pipeline.verify_text(text)


def verify_sync(
    text: str,
    *,
    dataset: str | None = None,
    mode: str | None = None,
) -> SentinelReport:
    return asyncio.run(sentinel_wrap(text, dataset=dataset, mode=mode))
