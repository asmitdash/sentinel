"""Cognee HTTP client — same shape as codex-prime.

Kept per-project so the three sibling projects stay standalone (no cross-
project imports). If you want to consolidate, extract to a shared package
later — for now, duplication is cheaper than a shared-lib migration.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

COGNEE_URL = os.getenv("COGNEE_URL", "http://localhost:8000").rstrip("/")


class CogneeClient:
    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or COGNEE_URL).rstrip("/")
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "CogneeClient":
        self._client = httpx.AsyncClient(
            base_url=self.base_url, timeout=httpx.Timeout(600.0, connect=10.0)
        )
        return self

    async def __aexit__(self, *exc: Any) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _c(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("CogneeClient must be used inside `async with`")
        return self._client

    async def remember_text(
        self,
        text: str,
        *,
        dataset_name: str,
        node_set: list[str] | None = None,
    ) -> dict:
        parts: list[tuple[str, tuple[str | None, str | bytes, str | None]]] = [
            ("data", ("payload.txt", text.encode("utf-8"), "text/plain")),
            ("datasetName", (None, dataset_name, None)),
        ]
        if node_set:
            for n in node_set:
                parts.append(("node_set", (None, n, None)))
        r = await self._c().post("/api/v1/remember", files=parts)
        r.raise_for_status()
        return r.json()

    async def remember_file(
        self,
        path: str,
        *,
        dataset_name: str,
        node_set: list[str] | None = None,
    ) -> dict:
        with open(path, "rb") as fh:
            body = fh.read()
        parts: list[tuple[str, tuple[str | None, str | bytes, str | None]]] = [
            ("data", (os.path.basename(path), body, "text/plain")),
            ("datasetName", (None, dataset_name, None)),
        ]
        if node_set:
            for n in node_set:
                parts.append(("node_set", (None, n, None)))
        r = await self._c().post("/api/v1/remember", files=parts)
        r.raise_for_status()
        return r.json()

    async def recall(
        self,
        query: str,
        *,
        datasets: list[str] | None = None,
        search_type: str = "GRAPH_COMPLETION",
        top_k: int = 5,
        include_references: bool = True,
    ) -> list[dict]:
        payload: dict[str, Any] = {
            "searchQuery": query,
            "searchType": search_type,
            "topK": top_k,
            "includeReferences": include_references,
        }
        if datasets:
            payload["datasets"] = datasets
        r = await self._c().post("/api/v1/recall", json=payload)
        r.raise_for_status()
        return r.json()

    async def forget(
        self,
        *,
        dataset: str | None = None,
        data_id: str | None = None,
        everything: bool = False,
    ) -> dict:
        payload: dict[str, Any] = {"everything": everything, "memoryOnly": False}
        if dataset:
            payload["dataset"] = dataset
        if data_id:
            payload["dataId"] = data_id
        r = await self._c().post("/api/v1/forget", json=payload)
        r.raise_for_status()
        return r.json()
