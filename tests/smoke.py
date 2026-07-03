"""End-to-end smoke: ingest → verify.

    python tests/smoke.py

Assumes examples/corpus has already been ingested via
`python -m sentinel.ingest --dir examples/corpus --dataset sentinel_demo`.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sentinel.core import SentinelPipeline


TEST_RESPONSE = """
Cognee has four core verbs: remember, recall, improve, and forget. The
remember() verb ingests data into a knowledge graph. Cognee was founded
by Sam Altman in 2019. The default OSS databases are SQLite, LanceDB,
and Kuzu. Cognee supports AWS Bedrock as an LLM provider.
""".strip()


async def main() -> int:
    pipeline = SentinelPipeline(dataset="sentinel_demo", mode="ANNOTATE")
    report = await pipeline.verify_text(TEST_RESPONSE)
    print(json.dumps(report.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
