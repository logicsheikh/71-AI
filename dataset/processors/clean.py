"""Cleaning, filtering, deduplication, and splitting for raw dataset records."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any

from ..io_utils import sha256_text
from ..sources.registry import Registry, Source
from .language import (
    analyze_script,
    detect_language,
    language_ratio,
    min_ratio_key,
)
from .normalize import normalize_text
from .pii import redact_pii

# \w plus the full Bengali block so combining vowel signs stay attached to words.
WORD_RE = re.compile(r"[\w\u0980-\u09FF]+", re.UNICODE)
_SIMHASH_MAX_TOKENS = 4000
_SIMHASH_BITS = 64


def extract_words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def count_words(text: str) -> int:
    return len(extract_words(text))


def simhash64(text: str, *, shingle_size: int = 3, max_tokens: int = _SIMHASH_MAX_TOKENS) -> int:
    """Compute a 64-bit SimHash over word shingles of the text."""
    tokens = [token.lower() for token in WORD_RE.findall(text)][:max_tokens]
    if not tokens:
        return 0
    if len(tokens) < shingle_size:
        shingles = {" ".join(tokens)}
    else:
        shingles = {
            " ".join(tokens[index : index + shingle_size])
            for index in range(len(tokens) - shingle_size + 1)
        }
    vector = [0] * _SIMHASH_BITS
    for shingle in shingles:
        digest = hashlib.blake2b(shingle.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        for bit in range(_SIMHASH_BITS):
            vector[bit] += 1 if (value >> bit) & 1 else -1
    result = 0
    for bit, weight in enumerate(vector):
        if weight > 0:
            result |= 1 << bit
    return result


def hamming_distance(left: int, right: int) -> int:
    return (left ^ right).bit_count()


def assign_split(content_hash: str, *, split_seed: str, validation_fraction: float) -> str:
    """Deterministically assign 'train' or 'validation' from a content hash."""
    digest = hashlib.sha256(f"{split_seed}:{content_hash}".encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:8], "big") / float(2**_SIMHASH_BITS)
    return "validation" if bucket < validation_fraction else "train"


def clean_records(
    records: list[dict[str, Any]],
    config: dict[str, Any],
    registry: Registry,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Clean raw records and return (documents, clean_statistics)."""
    drops: Counter[str] = Counter()
    pii_totals = Counter({"email": 0, "phone": 0})
    documents_redacted = 0
    by_source: dict[str, dict[str, int]] = {}
    sources_by_id: dict[str, Source] = {source.id: source for source in registry.sources}

    min_chars = int(config["min_chars"])
    max_chars = int(config["max_chars"])
    min_letters = int(config["min_letters"])
    min_unique_ratio = float(config["min_unique_word_ratio"])
    thresholds = config["language_thresholds"]
    validation_fraction = float(config["validation_fraction"])
    split_seed = str(config["split_seed"])
    near_cfg = config.get("near_duplicate") or {}
    near_enabled = bool(near_cfg.get("enabled", False))
    shingle_size = int(near_cfg.get("shingle_size", 3))
    max_hamming = int(near_cfg.get("max_hamming_distance", 3))

    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    kept_simhashes: list[int] = []
    documents: list[dict[str, Any]] = []
    output_counts: Counter[str] = Counter()

    def drop(reason: str, source_id: str) -> None:
        drops[reason] += 1
        if source_id in by_source:
            by_source[source_id]["dropped"] += 1

    for record in records:
        if not isinstance(record, dict):
            drop("invalid_record", "")
            continue
        source_id = str(record.get("source_id", ""))
        source = sources_by_id.get(source_id)
        if source is None:
            drop("unknown_source", source_id)
            continue
        bucket = by_source.setdefault(source_id, {"input": 0, "kept": 0, "dropped": 0})
        bucket["input"] += 1

        text = normalize_text(record.get("text"))
        if not text:
            drop("empty_text", source_id)
            continue
        if "\ufffd" in text:
            drop("invalid_encoding", source_id)
            continue
        if len(text) < min_chars:
            drop("too_short", source_id)
            continue
        if len(text) > max_chars:
            drop("too_long", source_id)
            continue

        script_stats = analyze_script(text)
        if int(script_stats["total_letters"]) < min_letters:
            drop("low_letters", source_id)
            continue
        ratio = language_ratio(script_stats, source.language)
        threshold = float(thresholds[source.language][min_ratio_key(source.language)])
        if ratio < threshold:
            drop("language_mismatch", source_id)
            continue
        detected = detect_language(script_stats)

        words = [word.lower() for word in extract_words(text)]
        if not words:
            drop("empty_text", source_id)
            continue
        if len(set(words)) / len(words) < min_unique_ratio:
            drop("low_diversity", source_id)
            continue

        text, pii_counts = redact_pii(text)
        if sum(pii_counts.values()) > 0:
            for key, value in pii_counts.items():
                pii_totals[key] += value
            documents_redacted += 1
            words = [word.lower() for word in extract_words(text)]

        record_id = str(record.get("id", "")).strip()
        if not record_id:
            record_id = f"{source_id}:{sha256_text(text)[:16]}"
        if record_id in seen_ids:
            drop("duplicate_id", source_id)
            continue

        content_hash = sha256_text(text)
        if content_hash in seen_hashes:
            drop("exact_duplicate", source_id)
            continue

        simhash = simhash64(text, shingle_size=shingle_size)
        if near_enabled:
            is_near = any(hamming_distance(simhash, kept) <= max_hamming for kept in kept_simhashes)
            if is_near:
                drop("near_duplicate", source_id)
                continue

        split = assign_split(
            content_hash,
            split_seed=split_seed,
            validation_fraction=validation_fraction,
        )
        title = normalize_text(str(record.get("title") or ""))[:300]
        url = str(record.get("url") or "") or source.url
        doc: dict[str, Any] = {
            "id": record_id,
            "source_id": source.id,
            "source_url": source.url,
            "language": source.language,
            "detected_language": detected,
            "license": source.license,
            "license_url": source.license_url,
            "attribution": source.attribution,
            "title": title,
            "url": url,
            "text": text,
            "char_count": len(text),
            "word_count": len(words),
            "content_hash": content_hash,
            "simhash": f"{simhash:016x}",
            "split": split,
            "collected_at": str(record.get("collected_at") or ""),
            "pii_redactions": {key: value for key, value in pii_counts.items() if value > 0},
        }
        documents.append(doc)
        seen_ids.add(record_id)
        seen_hashes.add(content_hash)
        kept_simhashes.append(simhash)
        bucket["kept"] += 1
        output_counts[source_id] += 1

    splits = Counter(doc["split"] for doc in documents)
    languages = Counter(doc["language"] for doc in documents)
    stats: dict[str, Any] = {
        "input_records": len(records),
        "kept_records": len(documents),
        "dropped_records": len(records) - len(documents),
        "drop_reasons": dict(sorted(drops.items())),
        "pii_redactions": {"email": pii_totals["email"], "phone": pii_totals["phone"]},
        "documents_redacted": documents_redacted,
        "splits": {"train": splits.get("train", 0), "validation": splits.get("validation", 0)},
        "languages": {"bn": languages.get("bn", 0), "en": languages.get("en", 0)},
        "by_source": dict(sorted(by_source.items())),
    }
    return documents, stats
