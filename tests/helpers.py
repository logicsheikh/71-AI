"""Test data builders shared across test modules."""

from __future__ import annotations

from typing import Any

from dataset.collectors.base import CollectContext, FetchResult


def make_bn_text(extra: str = "", words: int = 40) -> str:
    base = "বাংলা ভাষা দক্ষিণ এশিয়ার বাঙালি জাতির প্রধান কথ্য ও লেখ্য ভাষা। "
    return base + " ".join(f"শব্দ{index}" for index in range(words)) + (" " + extra if extra else "")


def make_en_text(extra: str = "", words: int = 40) -> str:
    base = "The Bengali language is an Indo-Aryan language spoken in South Asia. "
    return base + " ".join(f"word{index}" for index in range(words)) + (" " + extra if extra else "")


_BN_INITIALS = "কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহ"
_LATIN_INITIALS = "abcdefghijklmnopqrstuvwxyzabcdef"  # 32 entries, same cycle as Bangla


def make_source_text(source, *, variant: int = 0, words: int = 60, suffix: str = "") -> str:
    """Build a deterministic text whose vocabulary is unique per variant.

    Different variants share no content words, so SimHash keeps them far apart
    while each text still passes the script and diversity checks.
    """
    if source.language == "bn":
        head = "বাংলা ভাষা দক্ষিণ এশিয়ার বাঙালি জাতির প্রধান কথ্য ও লেখ্য ভাষা।"
        initial = _BN_INITIALS[variant % len(_BN_INITIALS)]
        tokens = [f"শব্দ{initial}{index}" for index in range(words)]
    else:
        head = "The Bengali language is an Indo-Aryan language spoken in South Asia."
        initial = _LATIN_INITIALS[variant % len(_LATIN_INITIALS)]
        tokens = [f"word{initial}{index}" for index in range(words)]
    text = head + " " + " ".join(tokens)
    if suffix:
        text += " " + suffix
    return text


def make_raw_record(
    source_id: str,
    text: str,
    *,
    record_id: str | None = None,
    title: str = "Sample title",
    url: str = "https://example.org/doc",
    collected_at: str = "2026-12-30T00:00:00Z",
) -> dict[str, Any]:
    return {
        "id": record_id or f"{source_id}:1",
        "source_id": source_id,
        "source_url": "https://example.org/source",
        "language": "bn" if "bn" in source_id else "en",
        "license": "CC-BY-SA-4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "attribution": "test",
        "title": title,
        "url": url,
        "text": text,
        "collected_at": collected_at,
    }


def raw_record_for_source(
    source,
    text: str,
    record_id: str,
    *,
    collected_at: str = "2026-12-30T00:00:00Z",
    title: str = "Sample title",
) -> dict[str, Any]:
    return {
        "id": f"{source.id}:{record_id}",
        "source_id": source.id,
        "source_url": source.url,
        "language": source.language,
        "license": source.license,
        "license_url": source.license_url,
        "attribution": source.attribution,
        "title": title,
        "url": source.url,
        "text": text,
        "collected_at": collected_at,
    }


class FakeCollector:
    """Deterministic in-memory collector used to test the pipeline offline."""

    name = "fake"
    required_params: tuple[str, ...] = ()

    def __init__(self, records_by_source: dict[str, list[dict[str, Any]]]):
        self.records_by_source = records_by_source

    def collect(self, source, limit: int, ctx: CollectContext) -> FetchResult:
        records = self.records_by_source.get(source.id, [])[:limit]
        return FetchResult(records=list(records), requests=1, errors=[])
