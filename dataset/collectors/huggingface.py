"""Collector for Hugging Face datasets-server row slices.

Uses the public ``/rows`` API, which returns a bounded slice of a dataset
split. Only registry-approved datasets/configs are fetched.
"""

from __future__ import annotations

import hashlib
import urllib.parse
from typing import Any

from ..sources.registry import Source
from .base import CollectContext, FetchError, FetchResult, fetch_json

DEFAULT_ROWS_ENDPOINT = "https://datasets-server.huggingface.co/rows"
MAX_PAGE_SIZE = 100


def build_rows_url(
    endpoint: str,
    *,
    dataset: str,
    config: str,
    split: str,
    offset: int,
    length: int,
) -> str:
    """Build a datasets-server rows URL with deterministic parameter order."""
    query = urllib.parse.urlencode(
        {
            "dataset": dataset,
            "config": config,
            "split": split,
            "offset": offset,
            "length": length,
        }
    )
    return f"{endpoint}?{query}"


class HuggingFaceRowsCollector:
    """Fetches bounded row pages from a Hugging Face dataset via datasets-server."""

    name = "huggingface_rows"
    required_params = ("dataset", "config", "split")

    def _convert(
        self,
        source: Source,
        row: dict[str, Any],
        *,
        ctx: CollectContext,
        text_field: str,
        id_field: str,
        title_field: str | None,
        url_field: str | None,
    ) -> dict[str, Any] | None:
        text = row.get(text_field)
        if not isinstance(text, str) or not text.strip():
            return None
        raw_id = row.get(id_field) if id_field else None
        if raw_id is None or str(raw_id).strip() == "":
            raw_id = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        title = row.get(title_field) if title_field else ""
        url = row.get(url_field) if url_field else ""
        return {
            "id": f"{source.id}:{raw_id}",
            "source_id": source.id,
            "source_url": source.url,
            "language": source.language,
            "license": source.license,
            "license_url": source.license_url,
            "attribution": source.attribution,
            "title": str(title or "")[:500],
            "url": str(url or "") or source.url,
            "text": text,
            "collected_at": ctx.collected_at,
        }

    def collect(self, source: Source, limit: int, ctx: CollectContext) -> FetchResult:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        params = source.params
        dataset = str(params["dataset"])
        config = str(params["config"])
        split = str(params["split"])
        endpoint = str(params.get("endpoint") or DEFAULT_ROWS_ENDPOINT)
        offset = int(params.get("offset", 0))
        page_size = min(MAX_PAGE_SIZE, max(1, int(params.get("page_size", MAX_PAGE_SIZE))), limit)
        text_field = str(params.get("text_field", "text"))
        id_field = str(params.get("id_field", "id"))
        title_field = params.get("title_field") or None
        url_field = params.get("url_field") or None

        result = FetchResult()
        while len(result.records) < limit:
            length = min(page_size, limit - len(result.records))
            url = build_rows_url(
                endpoint,
                dataset=dataset,
                config=config,
                split=split,
                offset=offset,
                length=length,
            )
            try:
                payload = fetch_json(
                    url,
                    user_agent=ctx.user_agent,
                    timeout=ctx.timeout,
                    max_retries=ctx.max_retries,
                    sleep=ctx.sleep,
                )
                result.requests += 1
            except FetchError as exc:
                result.errors.append(str(exc))
                break
            rows = payload.get("rows") if isinstance(payload, dict) else None
            if not isinstance(rows, list):
                result.errors.append(f"unexpected response shape from {url}: missing 'rows' list")
                break
            if not rows:
                break
            for item in rows:
                row = item.get("row") if isinstance(item, dict) else None
                if not isinstance(row, dict):
                    continue
                record = self._convert(
                    source,
                    row,
                    ctx=ctx,
                    text_field=text_field,
                    id_field=id_field,
                    title_field=title_field,
                    url_field=url_field,
                )
                if record is not None:
                    result.records.append(record)
                if len(result.records) >= limit:
                    break
            offset += len(rows)
            if len(rows) < length:
                break
            if ctx.delay_seconds > 0:
                ctx.sleep(ctx.delay_seconds)
        return result
