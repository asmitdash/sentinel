"""Ingest a corpus (directory of text files / markdown) into Cognee.

    python -m sentinel.ingest --dir examples/corpus --dataset sentinel_demo
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from sentinel.cognee_client import CogneeClient

TEXT_SUFFIXES = {".md", ".txt", ".markdown", ".rst"}


async def _ingest(dir_path: Path, dataset: str) -> None:
    if not dir_path.exists():
        raise SystemExit(f"corpus directory not found: {dir_path}")

    files = sorted(p for p in dir_path.rglob("*") if p.suffix.lower() in TEXT_SUFFIXES)
    if not files:
        raise SystemExit(f"no ingestable files in {dir_path}")

    print(f"[sentinel] ingesting {len(files)} files into dataset={dataset}")
    async with CogneeClient() as c:
        for p in files:
            rel = p.relative_to(dir_path).as_posix()
            print(f"  + {rel}")
            result = await c.remember_file(
                str(p),
                dataset_name=dataset,
                node_set=[f"source:{rel}", "kind:corpus"],
            )
            status = result.get("status", "?")
            print(f"    status={status}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="Corpus directory to ingest")
    ap.add_argument("--dataset", required=True, help="Target Cognee dataset name")
    args = ap.parse_args()
    asyncio.run(_ingest(Path(args.dir), args.dataset))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
