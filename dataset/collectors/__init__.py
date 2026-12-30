"""Collector registry: maps registry ``collector`` names to implementations."""

from __future__ import annotations

from .base import CollectContext, Collector, FetchError, FetchResult
from .huggingface import HuggingFaceRowsCollector


class CollectorNotFoundError(KeyError):
    """Raised when a registry references an unknown collector name."""


_COLLECTORS: dict[str, Collector] = {
    HuggingFaceRowsCollector.name: HuggingFaceRowsCollector(),
}


def get_collector(name: str) -> Collector:
    try:
        return _COLLECTORS[name]
    except KeyError as exc:
        raise CollectorNotFoundError(f"unknown collector: {name}") from exc


def collector_names() -> list[str]:
    return sorted(_COLLECTORS)


__all__ = [
    "CollectContext",
    "Collector",
    "CollectorNotFoundError",
    "FetchError",
    "FetchResult",
    "collector_names",
    "get_collector",
]
