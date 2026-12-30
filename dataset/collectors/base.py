"""Shared collector primitives: HTTP fetching, retry policy, result types."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from ..sources.registry import Source


class FetchError(RuntimeError):
    """Raised when an HTTP JSON request fails after retries."""


@dataclass
class CollectContext:
    """Shared per-run settings passed to collectors."""

    user_agent: str
    timeout: float = 30.0
    max_retries: int = 3
    delay_seconds: float = 0.0
    collected_at: str = ""
    sleep: Callable[[float], None] = time.sleep


@dataclass
class FetchResult:
    records: list[dict[str, Any]] = field(default_factory=list)
    requests: int = 0
    errors: list[str] = field(default_factory=list)


class Collector(Protocol):
    name: str
    required_params: tuple[str, ...]

    def collect(self, source: Source, limit: int, ctx: CollectContext) -> FetchResult: ...


def fetch_json(
    url: str,
    *,
    user_agent: str,
    timeout: float = 30.0,
    max_retries: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """GET a JSON document with bounded retries on 429/5xx/network errors."""
    if max_retries < 1:
        raise ValueError("max_retries must be >= 1")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": user_agent, "Accept": "application/json"},
        method="GET",
    )
    last_error: FetchError | None = None
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read().decode("utf-8")
            try:
                return json.loads(body)
            except json.JSONDecodeError as exc:
                raise FetchError(f"invalid JSON response from {url}: {exc}") from exc
        except urllib.error.HTTPError as exc:
            last_error = FetchError(f"HTTP {exc.code} for {url}")
            retryable = exc.code == 429 or 500 <= exc.code < 600
            if not retryable or attempt == max_retries - 1:
                raise last_error from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = FetchError(f"network error for {url}: {exc}")
            if attempt == max_retries - 1:
                raise last_error from exc
        sleep(min(30.0, 1.5**attempt))
    raise last_error or FetchError(f"failed to fetch {url}")
