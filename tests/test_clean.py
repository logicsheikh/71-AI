from __future__ import annotations

import copy

from dataset.processors.clean import (
    assign_split,
    clean_records,
    count_words,
    hamming_distance,
    simhash64,
)
from tests.helpers import make_bn_text, make_en_text, make_source_text, raw_record_for_source


def _source(registry, source_id):
    return registry.by_id(source_id)


def _records_for_all_sources(registry):
    records = []
    for variant, source in enumerate(registry.enabled()):
        records.append(
            raw_record_for_source(
                source,
                make_source_text(source, variant=variant, words=60),
                f"{source.language}-1",
            )
        )
    return records


def test_clean_accepts_valid_bn_and_en_documents(base_config, registry):
    records = _records_for_all_sources(registry)
    documents, stats = clean_records(records, base_config, registry)

    assert len(documents) == 4
    assert stats["input_records"] == 4
    assert stats["kept_records"] == 4
    assert stats["dropped_records"] == 0
    assert stats["languages"] == {"bn": 2, "en": 2}
    assert set(stats["by_source"]) == {source.id for source in registry.enabled()}
    ids = {doc["id"] for doc in documents}
    assert ids == {
        "hf-wikipedia-bn:bn-1",
        "hf-wikipedia-en:en-1",
        "hf-fineweb2-bn:bn-1",
        "hf-fineweb-en:en-1",
    }
    for doc in documents:
        assert doc["split"] in ("train", "validation")
        assert doc["char_count"] == len(doc["text"])
        assert doc["word_count"] == count_words(doc["text"])
        assert doc["detected_language"] == doc["language"]
        assert doc["pii_redactions"] == {}
        assert len(doc["content_hash"]) == 64
        assert len(doc["simhash"]) == 16
        assert doc["license"] in {"CC-BY-SA-4.0", "ODC-BY-1.0"}
        assert doc["license_url"].startswith("https://")
    assert stats["splits"]["train"] + stats["splits"]["validation"] == 4


def test_clean_drops_short_long_and_empty_text(base_config, registry):
    source = _source(registry, "hf-wikipedia-en")
    config = copy.deepcopy(base_config)
    config["min_chars"] = 50
    config["max_chars"] = 5000
    records = [
        raw_record_for_source(source, "short text", "short"),
        raw_record_for_source(source, "word " * 2000, "long"),
        raw_record_for_source(source, "   \n\t ", "empty"),
        raw_record_for_source(source, make_en_text(), "ok"),
    ]
    documents, stats = clean_records(records, config, registry)

    assert [doc["id"] for doc in documents] == ["hf-wikipedia-en:ok"]
    assert stats["drop_reasons"] == {
        "empty_text": 1,
        "too_long": 1,
        "too_short": 1,
    }
    assert stats["by_source"]["hf-wikipedia-en"] == {"input": 4, "kept": 1, "dropped": 3}


def test_clean_rejects_invalid_encoding_and_low_letters(base_config, registry):
    source = _source(registry, "hf-wikipedia-en")
    records = [
        raw_record_for_source(source, make_en_text() + " \ufffd", "encoding"),
        raw_record_for_source(source, "1234 5678 !!! " * 30, "letters"),
    ]
    documents, stats = clean_records(records, base_config, registry)
    assert documents == []
    assert stats["drop_reasons"]["invalid_encoding"] == 1
    assert stats["drop_reasons"]["low_letters"] == 1


def test_clean_language_mismatch_and_detection(base_config, registry):
    bn_source = _source(registry, "hf-wikipedia-bn")
    en_source = _source(registry, "hf-wikipedia-en")
    records = [
        # Declared bn but written in English.
        raw_record_for_source(bn_source, make_en_text(), "wrong-script"),
        # Declared en but written in Bangla.
        raw_record_for_source(en_source, make_bn_text(), "wrong-script-2"),
        raw_record_for_source(bn_source, make_bn_text(), "good-bn"),
        raw_record_for_source(en_source, make_en_text(), "good-en"),
    ]
    documents, stats = clean_records(records, base_config, registry)
    assert [doc["id"] for doc in documents] == [
        "hf-wikipedia-bn:good-bn",
        "hf-wikipedia-en:good-en",
    ]
    assert stats["drop_reasons"] == {"language_mismatch": 2}


def test_clean_mixed_language_ratio_thresholds(base_config, registry):
    en_source = _source(registry, "hf-wikipedia-en")
    # Roughly half Bangla letters, half Latin letters: below 0.65 Latin threshold.
    mixed = make_bn_text() + " " + make_en_text()
    records = [raw_record_for_source(en_source, mixed, "mixed")]
    documents, stats = clean_records(records, base_config, registry)
    assert documents == []
    assert stats["drop_reasons"] == {"language_mismatch": 1}


def test_clean_low_diversity_is_dropped(base_config, registry):
    source = _source(registry, "hf-wikipedia-en")
    repeated = " ".join(["repeat"] * 200)
    records = [raw_record_for_source(source, repeated, "repeated")]
    documents, stats = clean_records(records, base_config, registry)
    assert documents == []
    assert stats["drop_reasons"] == {"low_diversity": 1}


def test_clean_redacts_pii_and_records_counts(base_config, registry):
    source = _source(registry, "hf-wikipedia-en")
    text = make_en_text("Contact editor@example.org or call +880 1712-345678 today.")
    records = [raw_record_for_source(source, text, "pii")]
    documents, stats = clean_records(records, base_config, registry)

    assert len(documents) == 1
    doc = documents[0]
    assert "editor@example.org" not in doc["text"]
    assert "1712-345678" not in doc["text"]
    assert "[REDACTED_EMAIL]" in doc["text"]
    assert "[REDACTED_PHONE]" in doc["text"]
    assert doc["pii_redactions"] == {"email": 1, "phone": 1}
    assert stats["pii_redactions"] == {"email": 1, "phone": 1}
    assert stats["documents_redacted"] == 1


def test_clean_normalizes_text(base_config, registry):
    source = _source(registry, "hf-wikipedia-en")
    text = "\ufeff" + make_en_text().replace("  ", "\u00a0  ") + "\u0007"
    records = [raw_record_for_source(source, text, "norm")]
    documents, _ = clean_records(records, base_config, registry)
    assert len(documents) == 1
    assert "\ufeff" not in documents[0]["text"]
    assert "\u00a0" not in documents[0]["text"]
    assert "\u0007" not in documents[0]["text"]


def test_clean_deduplicates_ids_exact_and_near_duplicates(base_config, registry):
    source = _source(registry, "hf-wikipedia-en")
    base_text = make_en_text(words=200)
    records = [
        raw_record_for_source(source, base_text, "a"),
        raw_record_for_source(source, base_text, "a"),  # duplicate id
        raw_record_for_source(source, base_text, "b"),  # exact duplicate text
        raw_record_for_source(source, base_text + " nearextra", "c"),  # simhash near duplicate
        raw_record_for_source(source, make_bn_text(), "d"),  # wrong orientation? en source, bn text
        raw_record_for_source(
            source,
            " ".join(f"galaxy{i} orbit{i} telescope{i} nebula{i}" for i in range(40)),
            "e",
        ),
    ]
    documents, stats = clean_records(records, base_config, registry)

    ids = [doc["id"] for doc in documents]
    assert "hf-wikipedia-en:a" in ids
    assert "hf-wikipedia-en:b" not in ids
    assert "hf-wikipedia-en:c" not in ids
    assert "hf-wikipedia-en:d" not in ids
    assert "hf-wikipedia-en:e" in ids
    assert stats["drop_reasons"]["duplicate_id"] == 1
    assert stats["drop_reasons"]["exact_duplicate"] == 1
    assert stats["drop_reasons"]["near_duplicate"] == 1
    assert stats["drop_reasons"]["language_mismatch"] == 1


def test_near_duplicates_can_be_disabled(base_config, registry):
    config = copy.deepcopy(base_config)
    config["near_duplicate"]["enabled"] = False
    source = _source(registry, "hf-wikipedia-en")
    base_text = make_en_text(words=200)
    records = [
        raw_record_for_source(source, base_text, "a"),
        raw_record_for_source(source, base_text + " nearextra", "c"),
    ]
    documents, stats = clean_records(records, config, registry)
    assert len(documents) == 2
    assert "near_duplicate" not in stats["drop_reasons"]


def test_clean_drops_unknown_source_and_non_object_records(base_config, registry):
    records = [
        "not a record",
        {"id": "x", "source_id": "unknown", "text": make_en_text()},
    ]
    documents, stats = clean_records(records, base_config, registry)
    assert documents == []
    assert stats["drop_reasons"] == {"invalid_record": 1, "unknown_source": 1}


def test_split_is_deterministic_and_respects_fraction():
    content_hash = "a" * 64
    first = assign_split(content_hash, split_seed="seed", validation_fraction=0.05)
    for _ in range(5):
        assert assign_split(content_hash, split_seed="seed", validation_fraction=0.05) == first
    assert assign_split(content_hash, split_seed="seed", validation_fraction=0.0) == "train"
    assert assign_split(content_hash, split_seed="seed", validation_fraction=0.999999) == "validation"
    # Different seed may change the bucket for at least one of many hashes.
    hashes = [f"{index:064x}" for index in range(200)]
    seed_a = [assign_split(h, split_seed="a", validation_fraction=0.5) for h in hashes]
    seed_b = [assign_split(h, split_seed="b", validation_fraction=0.5) for h in hashes]
    assert seed_a != seed_b
    assert 30 < seed_a.count("validation") < 170


def test_simhash_is_stable_and_measures_similarity():
    text = make_en_text(words=100)
    assert simhash64(text) == simhash64(text)
    assert hamming_distance(simhash64(text), simhash64(text)) == 0
    assert hamming_distance(simhash64(text), simhash64(make_en_text(words=100) + " extra")) <= 3
    distant = " ".join(f"galaxy{i} orbit{i} telescope{i} nebula{i}" for i in range(40))
    assert hamming_distance(simhash64(text), simhash64(distant)) > 10


def test_preserves_attribution_fields(base_config, registry):
    records = _records_for_all_sources(registry)
    documents, _ = clean_records(records, base_config, registry)
    for doc in documents:
        source = registry.by_id(doc["source_id"])
        assert doc["source_url"] == source.url
        assert doc["license"] == source.license
        assert doc["license_url"] == source.license_url
        assert doc["attribution"] == source.attribution
        assert doc["language"] == source.language
