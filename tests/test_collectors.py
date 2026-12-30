from __future__ import annotations

import urllib.error
import urllib.parse
from dataclasses import replace

import pytest

from dataset.collectors import CollectorNotFoundError, collector_names, get_collector
from dataset.collectors.base import CollectContext, FetchError, fetch_json
from dataset.collectors.huggingface import HuggingFaceRowsCollector, build_rows_url


def _ctx() -> CollectContext:
    return CollectContext(
        user_agent="test-agent",
        timeout=5,
        max_retries=2,
        delay_seconds=0.0,
        collected_at="2026-12-30T00:00:00Z",
        sleep=lambda _: None,
    )


def _query(url: str) -> dict[str, list[str]]:
    return urllib.parse.parse_qs(urllib.parse.urlparse(url).query)


def test_build_rows_url_encodes_parameters():
    url = build_rows_url(
        "https://example.test/rows",
        dataset="org/dataset",
        config="20231101.bn",
        split="train",
        offset=20,
        length=10,
    )
    assert url.startswith("https://example.test/rows?")
    assert _query(url) == {
        "dataset": ["org/dataset"],
        "config": ["20231101.bn"],
        "split": ["train"],
        "offset": ["20"],
        "length": ["10"],
    }


def test_collector_registry_resolves_known_and_unknown():
    assert "huggingface_rows" in collector_names()
    assert isinstance(get_collector("huggingface_rows"), HuggingFaceRowsCollector)
    with pytest.raises(CollectorNotFoundError):
        get_collector("does-not-exist")


def test_huggingface_collector_paginates_and_maps_fields(monkeypatch, registry):
    base = registry.by_id("hf-wikipedia-bn")
    source = replace(
        base,
        params={
            "dataset": "org/ds",
            "config": "cfg",
            "split": "train",
            "offset": 100,
            "page_size": 2,
            "text_field": "content",
            "id_field": "key",
            "title_field": "heading",
            "url_field": "link",
        },
    )
    pages = {
        100: [
            {"row": {"key": "a", "heading": "A", "link": "https://a.test", "content": "alpha"}},
            {"row": {"key": "b", "heading": "B", "link": "https://b.test", "content": "beta"}},
        ],
        102: [
            {"row": {"key": "c", "heading": "C", "link": "https://c.test", "content": "gamma"}},
            {"row": {"key": "d", "heading": "D", "content": ""}},  # empty text skipped
        ],
        104: [
            {"row": {"heading": "E", "content": "epsilon"}},  # missing id -> fallback hash
        ],
    }
    calls: list[dict[str, list[str]]] = []

    def fake_fetch(url, **kwargs):
        query = _query(url)
        calls.append(query)
        assert kwargs["user_agent"] == "test-agent"
        offset = int(query["offset"][0])
        return {"rows": pages.get(offset, [])}

    monkeypatch.setattr("dataset.collectors.huggingface.fetch_json", fake_fetch)
    result = HuggingFaceRowsCollector().collect(source, 5, _ctx())

    assert result.errors == []
    assert result.requests == 3
    assert [record["id"] for record in result.records[:3]] == [
        "hf-wikipedia-bn:a",
        "hf-wikipedia-bn:b",
        "hf-wikipedia-bn:c",
    ]
    assert result.records[0]["title"] == "A"
    assert result.records[0]["url"] == "https://a.test"
    assert result.records[0]["text"] == "alpha"
    assert result.records[0]["collected_at"] == "2026-12-30T00:00:00Z"
    assert result.records[0]["license"] == "CC-BY-SA-4.0"
    assert len(result.records) == 4
    # Requests used the configured offset and shrinking page lengths.
    assert [(call["offset"][0], call["length"][0]) for call in calls] == [
        ("100", "2"),
        ("102", "2"),
        ("104", "2"),
    ]
    # Missing raw id falls back to a deterministic hash-based id.
    assert result.records[-1]["id"] == f"hf-wikipedia-bn:{result.records[-1]['id'].split(':', 1)[1]}"
    assert len(result.records[-1]["id"].split(":", 1)[1]) == 16


def test_huggingface_collector_stops_on_empty_page(monkeypatch, registry):
    source = registry.by_id("hf-wikipedia-bn")
    calls = []

    def fake_fetch(url, **kwargs):
        calls.append(url)
        return {"rows": []}

    monkeypatch.setattr("dataset.collectors.huggingface.fetch_json", fake_fetch)
    result = HuggingFaceRowsCollector().collect(source, 5, _ctx())
    assert result.records == []
    assert result.errors == []
    assert len(calls) == 1


def test_huggingface_collector_records_fetch_errors(monkeypatch, registry):
    base = registry.by_id("hf-wikipedia-bn")
    source = replace(
        base,
        params={
            "dataset": "org/ds",
            "config": "cfg",
            "split": "train",
            "offset": 0,
            "page_size": 1,
        },
    )
    calls = 0

    def fake_fetch(url, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return {"rows": [{"row": {"id": "1", "title": "T", "url": "https://x.test", "text": "one"}}]}
        raise FetchError("boom")

    monkeypatch.setattr("dataset.collectors.huggingface.fetch_json", fake_fetch)
    result = HuggingFaceRowsCollector().collect(source, 5, _ctx())
    assert len(result.records) == 1
    assert result.errors == ["boom"]
    assert result.requests == 1


class _FakeResponse:
    def __init__(self, payload: bytes):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self.payload


def test_fetch_json_retries_retryable_statuses(monkeypatch):
    attempts = 0
    sleeps: list[float] = []

    def fake_urlopen(request, timeout):
        nonlocal attempts
        attempts += 1
        assert request.get_header("User-agent") == "test-agent"
        if attempts < 3:
            raise urllib.error.HTTPError(request.full_url, 503, "unavailable", None, None)
        return _FakeResponse(b'{"ok": true}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    data = fetch_json("https://example.test/data", user_agent="test-agent", max_retries=3, sleep=sleeps.append)
    assert data == {"ok": True}
    assert attempts == 3
    assert len(sleeps) == 2


def test_fetch_json_does_not_retry_404(monkeypatch):
    attempts = 0
    sleeps: list[float] = []

    def fake_urlopen(request, timeout):
        nonlocal attempts
        attempts += 1
        raise urllib.error.HTTPError(request.full_url, 404, "not found", None, None)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(FetchError, match="HTTP 404"):
        fetch_json("https://example.test/missing", user_agent="test-agent", max_retries=3, sleep=sleeps.append)
    assert attempts == 1
    assert sleeps == []


def test_fetch_json_rejects_invalid_json(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout: _FakeResponse(b"<html>not json</html>"),
    )
    with pytest.raises(FetchError, match="invalid JSON"):
        fetch_json("https://example.test/bad", user_agent="test-agent", sleep=lambda _: None)
