from __future__ import annotations

import copy
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

import pytest

from dataset import pipeline
from dataset.collectors.base import CollectContext, FetchResult
from dataset.io_utils import read_json, read_jsonl, sha256_file
from tests.helpers import make_bn_text, make_en_text, make_source_text

DATE = "2026-12-30"


class FakeRegistryCollector:
    """Offline collector that builds records from the source's own metadata."""

    name = "huggingface_rows"
    required_params = ()

    def __init__(self):
        self.calls = []

    def collect(self, source, limit: int, ctx: CollectContext) -> FetchResult:
        self.calls.append((source.id, limit, ctx.collected_at))
        records = []
        for index in range(min(2, limit)):
            variant = sum(ord(ch) for ch in source.id) + index * 7
            text = make_source_text(
                source,
                variant=variant,
                words=60 + index * 10,
                suffix=(
                    " Contact editor@example.org or call +880 1712-345678."
                    if index == 1
                    else " A second sample paragraph with useful linguistic variety."
                ),
            )
            records.append(
                {
                    "id": f"{source.id}:{index}",
                    "source_id": source.id,
                    "source_url": source.url,
                    "language": source.language,
                    "license": source.license,
                    "license_url": source.license_url,
                    "attribution": source.attribution,
                    "title": f"Title {index} for {source.id}",
                    "url": f"https://example.org/{source.id}/{index}",
                    "text": text,
                    "collected_at": ctx.collected_at,
                }
            )
        return FetchResult(records=records, requests=1, errors=[])


@pytest.fixture()
def temp_env(tmp_path, base_config, registry, monkeypatch):
    config = copy.deepcopy(base_config)
    registry_copy = tmp_path / "dataset" / "sources" / "registry.json"
    registry_copy.parent.mkdir(parents=True)
    shutil.copy2("dataset/sources/registry.json", registry_copy)
    config["_config_path"] = str(registry_copy.parent.parent.parent / "configs" / "dataset.json")
    collector = FakeRegistryCollector()
    monkeypatch.setattr(pipeline, "get_collector", lambda name: collector)
    return {
        "root": tmp_path,
        "config": config,
        "registry": registry,
        "collector": collector,
    }


def _run_pipeline(env, date=DATE):
    config, root, registry = env["config"], env["root"], env["registry"]
    raw_manifest = pipeline.collect_dataset(
        config, date=date, root=root, registry=registry
    )
    clean_manifest = pipeline.clean_dataset(
        config, date=date, root=root, registry=registry
    )
    validation = pipeline.validate_dataset(
        config, date=date, root=root, registry=registry
    )
    report = pipeline.build_report(config, date=date, root=root)
    return raw_manifest, clean_manifest, validation, report


def test_collect_clean_validate_report_end_to_end(temp_env):
    raw_manifest, clean_manifest, validation, report = _run_pipeline(temp_env)
    config, root = temp_env["config"], temp_env["root"]

    # Collect
    assert raw_manifest["date"] == DATE
    assert raw_manifest["total_records"] == 8
    assert raw_manifest["failed_sources"] == []
    assert len(raw_manifest["sources"]) == 4
    for entry in raw_manifest["sources"]:
        raw_file = root / "data" / "raw" / DATE / f"{entry['id']}.jsonl"
        assert raw_file.exists()
        assert sha256_file(raw_file) == entry["raw_sha256"]
        assert len(read_jsonl(raw_file)) == 2
        assert entry["status"] == "ok"
        assert entry["license_url"].startswith("https://")
    assert (root / "data" / "raw" / DATE / "manifest.json").exists()

    # Clean
    assert clean_manifest["input_records"] == 8
    assert clean_manifest["kept_records"] == 8
    assert clean_manifest["dropped_records"] == 0
    assert clean_manifest["languages"] == {"bn": 4, "en": 4}
    assert clean_manifest["splits"]["train"] + clean_manifest["splits"]["validation"] == 8
    assert clean_manifest["pii_redactions"] == {"email": 4, "phone": 4}
    assert clean_manifest["documents_redacted"] == 4
    processed = root / "data" / "processed" / DATE
    documents = read_jsonl(processed / "documents.jsonl")
    train = read_jsonl(processed / "train.jsonl")
    validation_docs = read_jsonl(processed / "validation.jsonl")
    assert len(documents) == 8
    assert len(train) + len(validation_docs) == 8
    assert sha256_file(processed / "documents.jsonl") == clean_manifest["records_sha256"]
    assert sha256_file(processed / "train.jsonl") == clean_manifest["train_sha256"]
    assert (
        sha256_file(processed / "validation.jsonl")
        == clean_manifest["validation_sha256"]
    )
    for doc in documents:
        assert "editor@example.org" not in doc["text"]
        assert "1712-345678" not in doc["text"]

    # Validate
    assert validation["passed"] is True
    assert validation["errors"] == []
    checks = {check["id"]: check["status"] for check in validation["checks"]}
    assert set(checks.values()) == {"pass"}
    assert checks["raw_provenance_checksums"] == "pass"
    assert validation["splits"]["leakage_checked"] is True
    assert validation["totals"]["documents"] == 8
    assert validation["dataset_version"] == f"71-ai-dataset-{DATE}"
    assert (processed / "validation_report.json").exists()

    # Report
    assert report["validation"]["passed"] is True
    assert report["documents_sha256"] == clean_manifest["records_sha256"]
    md_path = root / "reports" / "dataset_stats.md"
    json_path = root / "reports" / "dataset_stats.json"
    assert md_path.exists() and json_path.exists()
    markdown = md_path.read_text(encoding="utf-8")
    assert f"71-ai-dataset-{DATE}" in markdown
    assert "PASSED" in markdown
    for entry in raw_manifest["sources"]:
        assert entry["id"] in markdown
    assert read_json(json_path)["validation"]["passed"] is True


def test_clean_redacts_and_drops_duplicates_in_pipeline(tmp_path, base_config, registry, monkeypatch):
    config = copy.deepcopy(base_config)
    root = tmp_path
    (root / "dataset" / "sources").mkdir(parents=True)
    shutil.copy2("dataset/sources/registry.json", root / "dataset/sources/registry.json")

    records = {}
    for variant, source in enumerate(registry.enabled()):
        text = make_source_text(source, variant=variant, words=60)
        records[source.id] = [
            {
                "id": f"{source.id}:ok",
                "source_id": source.id,
                "source_url": source.url,
                "language": source.language,
                "license": source.license,
                "license_url": source.license_url,
                "attribution": source.attribution,
                "title": "t",
                "url": source.url,
                "text": text,
                "collected_at": "2026-12-30T00:00:00Z",
            }
        ]

    class DupCollector:
        def collect(self, source, limit, ctx):
            items = list(records[source.id])
            if source.id == "hf-wikipedia-en":
                items.append(dict(items[0], id=f"{source.id}:duplicate-text"))
            return FetchResult(records=items[:limit], requests=1, errors=[])

    monkeypatch.setattr(pipeline, "get_collector", lambda name: DupCollector())
    raw = pipeline.collect_dataset(config, date=DATE, root=root, registry=registry)
    assert raw["failed_sources"] == []
    manifest = pipeline.clean_dataset(config, date=DATE, root=root, registry=registry)
    assert manifest["kept_records"] + manifest["dropped_records"] == manifest["input_records"] == 5
    assert manifest["kept_records"] == 4
    assert manifest["drop_reasons"] == {"exact_duplicate": 1}
    for source_id, bucket in manifest["by_source"].items():
        assert bucket == {"input": 2 if source_id == "hf-wikipedia-en" else 1, "kept": 1, "dropped": 1 if source_id == "hf-wikipedia-en" else 0}


def test_pipeline_rejects_missing_prerequisites(temp_env):
    config, root, registry = temp_env["config"], temp_env["root"], temp_env["registry"]
    with pytest.raises(pipeline.PipelineError, match="raw manifest not found"):
        pipeline.clean_dataset(config, date=DATE, root=root, registry=registry)
    with pytest.raises(pipeline.PipelineError, match="processed dataset not found"):
        pipeline.validate_dataset(config, date=DATE, root=root, registry=registry)
    with pytest.raises(pipeline.PipelineError, match="validation report not found"):
        pipeline.build_report(config, date=DATE, root=root)


def test_collect_fails_source_clearly_and_limit_override(temp_env, monkeypatch):
    config, root, registry = temp_env["config"], temp_env["root"], temp_env["registry"]

    def bad_collector(name):
        class Bad:
            def collect(self, source, limit, ctx):
                if source.id == "hf-fineweb-en":
                    raise RuntimeError("network down")
                return FakeRegistryCollector().collect(source, limit, ctx)

        return Bad()

    monkeypatch.setattr(pipeline, "get_collector", bad_collector)
    manifest = pipeline.collect_dataset(
        config, date=DATE, limit=1, root=root, registry=registry
    )
    assert manifest["failed_sources"] == ["hf-fineweb-en"]
    assert manifest["total_records"] == 3
    by_id = {entry["id"]: entry for entry in manifest["sources"]}
    assert by_id["hf-wikipedia-bn"]["records"] == 1
    assert by_id["hf-fineweb-en"]["status"] == "failed"
    assert by_id["hf-fineweb-en"]["records"] == 0
    assert "network down" in by_id["hf-fineweb-en"]["errors"][0]
    assert (root / "data" / "raw" / DATE / "hf-fineweb-en.jsonl").exists()


def test_invalid_date_and_unknown_source_raise(temp_env):
    config, root, registry = temp_env["config"], temp_env["root"], temp_env["registry"]
    with pytest.raises(pipeline.PipelineError, match="invalid date"):
        pipeline.validate_date("30-12-2026")
    with pytest.raises(Exception, match="unknown source id"):
        pipeline.collect_dataset(
            config, date=DATE, source_ids=["missing"], root=root, registry=registry
        )
    with pytest.raises(pipeline.PipelineError, match="--limit"):
        pipeline.collect_dataset(
            config, date=DATE, limit=0, root=root, registry=registry
        )


def test_validate_detects_raw_checksum_tampering(temp_env):
    config, root, registry = temp_env["config"], temp_env["root"], temp_env["registry"]
    pipeline.collect_dataset(config, date=DATE, root=root, registry=registry)
    pipeline.clean_dataset(config, date=DATE, root=root, registry=registry)
    raw_file = root / "data" / "raw" / DATE / "hf-wikipedia-bn.jsonl"
    raw_file.write_text(raw_file.read_text(encoding="utf-8") + '{"tampered": true}\n', encoding="utf-8")
    report = pipeline.validate_dataset(config, date=DATE, root=root, registry=registry)
    assert report["passed"] is False
    checks = {check["id"]: check["status"] for check in report["checks"]}
    assert checks["raw_provenance_checksums"] == "fail"


def test_package_release_archive_and_checksums(temp_env):
    raw_manifest, clean_manifest, validation, report = _run_pipeline(temp_env)
    config, root = temp_env["config"], temp_env["root"]
    result = pipeline.package_dataset(config, date=DATE, root=root)

    version = f"71-ai-dataset-{DATE}"
    assert result["version"] == version
    archive = root / "dist" / f"{version}.tar.gz"
    sha_sidecar = root / "dist" / f"{version}.tar.gz.sha256"
    assert archive.exists() and sha_sidecar.exists()
    assert result["archive_sha256"] == sha256_file(archive)
    assert sha256_file(archive) in sha_sidecar.read_text(encoding="utf-8")
    assert result["documents_sha256"] == clean_manifest["records_sha256"]

    extract_dir = root / "extracted"
    extract_dir.mkdir()
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(extract_dir, filter="data")
    release_dir = extract_dir / version
    assert (release_dir / "documents.jsonl").exists()
    assert (release_dir / "clean_manifest.json").exists()
    assert (release_dir / "validation_report.json").exists()
    assert (release_dir / "collection_manifest.json").exists()
    assert (release_dir / "README.md").exists()
    checksum_file = release_dir / "checksums.sha256"
    assert checksum_file.exists()
    lines = [line for line in checksum_file.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 5
    for line in lines:
        expected, filename = line.split("  ", 1)
        assert hashlib.sha256((release_dir / filename).read_bytes()).hexdigest() == expected
    card = (release_dir / "README.md").read_text(encoding="utf-8")
    assert version in card
    assert "CC-BY-SA-4.0" in card
    assert "ODC-BY-1.0" in card
    assert "sha256sum -c checksums.sha256" in card


def test_package_refuses_failed_validation_and_bad_version(temp_env):
    config, root, registry = temp_env["config"], temp_env["root"], temp_env["registry"]
    pipeline.collect_dataset(config, date=DATE, root=root, registry=registry)
    pipeline.clean_dataset(config, date=DATE, root=root, registry=registry)
    pipeline.validate_dataset(config, date=DATE, root=root, registry=registry)
    validation_path = root / "data" / "processed" / DATE / "validation_report.json"
    validation = read_json(validation_path)
    validation["passed"] = False
    validation["errors"] = ["forced failure"]
    validation_path.write_text(json.dumps(validation), encoding="utf-8")
    with pytest.raises(pipeline.PipelineError, match="refusing to package"):
        pipeline.package_dataset(config, date=DATE, root=root)

    validation["passed"] = True
    validation_path.write_text(json.dumps(validation), encoding="utf-8")
    with pytest.raises(pipeline.PipelineError, match="invalid release version"):
        pipeline.package_dataset(config, date=DATE, version="../evil", root=root)


def test_package_without_existing_report_uses_validation_report(temp_env):
    config, root, registry = temp_env["config"], temp_env["root"], temp_env["registry"]
    pipeline.collect_dataset(config, date=DATE, root=root, registry=registry)
    pipeline.clean_dataset(config, date=DATE, root=root, registry=registry)
    pipeline.validate_dataset(config, date=DATE, root=root, registry=registry)
    result = pipeline.package_dataset(config, date=DATE, root=root)
    card = (
        root / "dist" / result["version"] / "README.md"
    ).read_text(encoding="utf-8")
    assert "PASSED" in card
    assert "71-ai-dataset-2026-12-30" in card


def test_pipeline_fails_when_no_source_records_collected(tmp_path, base_config, registry, monkeypatch):
    config = copy.deepcopy(base_config)
    root = tmp_path
    with pytest.raises(pipeline.PipelineError, match="no enabled source"):
        pipeline.collect_dataset(
            config,
            date=DATE,
            root=root,
            registry=type(registry)(schema_version=1, sources=()),
        )
