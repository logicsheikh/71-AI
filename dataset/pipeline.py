"""End-to-end dataset pipeline stages used by the CLI scripts and workflows."""

from __future__ import annotations

import json
import shutil
import tarfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .collectors import CollectContext, get_collector
from .config import PROJECT_ROOT, resolve_path
from .io_utils import (
    read_json,
    read_jsonl,
    sha256_file,
    sha256_text,
    utc_now,
    utc_today,
    write_json,
    write_jsonl,
)
from .logging_utils import get_logger
from .processors.clean import clean_records
from .reporting import render_dataset_card, render_markdown
from .sources.registry import Registry, load_registry
from .validators.dataset_validator import validate_dataset_records

PIPELINE_VERSION = "0.1.0"


class PipelineError(RuntimeError):
    """Raised when a pipeline stage cannot run or fails."""


def validate_date(date: str | None) -> str:
    value = date or utc_today()
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise PipelineError(f"invalid date {value!r}; expected YYYY-MM-DD") from exc
    return value


def _resolve_registry(
    config: dict[str, Any], root: Path, registry: Registry | None
) -> Registry:
    if registry is not None:
        return registry
    return load_registry(resolve_path(config, "registry_path", root))


def _config_sha256(config: dict[str, Any]) -> str:
    path_value = config.get("_config_path")
    if path_value:
        path = Path(path_value)
        if path.exists():
            return sha256_file(path)
    public = {key: value for key, value in config.items() if not key.startswith("_")}
    return sha256_text(json.dumps(public, sort_keys=True, ensure_ascii=False))


def raw_data_dir(config: dict[str, Any], date: str, root: Path) -> Path:
    return resolve_path(config, "data_dir", root) / "raw" / date


def processed_data_dir(config: dict[str, Any], date: str, root: Path) -> Path:
    return resolve_path(config, "data_dir", root) / "processed" / date


def collect_dataset(
    config: dict[str, Any],
    *,
    date: str | None = None,
    source_ids: list[str] | None = None,
    limit: int | None = None,
    root: Path | str | None = None,
    registry: Registry | None = None,
) -> dict[str, Any]:
    """Collect raw records from approved registry sources and write a manifest."""
    root_path = Path(root) if root is not None else PROJECT_ROOT
    date = validate_date(date)
    registry = _resolve_registry(config, root_path, registry)
    sources = registry.select(source_ids)
    if not sources:
        raise PipelineError("no enabled sources selected for collection")
    if limit is not None and limit < 1:
        raise PipelineError("--limit must be >= 1")
    logger = get_logger("71ai.collect")
    out_dir = raw_data_dir(config, date, root_path)
    out_dir.mkdir(parents=True, exist_ok=True)

    started_at = utc_now()
    ctx = CollectContext(
        user_agent=str(config["user_agent"]),
        timeout=float(config["request_timeout_seconds"]),
        max_retries=int(config["max_retries"]),
        delay_seconds=float(config.get("request_delay_seconds", 0.0)),
        collected_at=started_at,
    )

    source_entries: list[dict[str, Any]] = []
    for source in sources:
        effective_limit = (
            int(limit)
            if limit is not None
            else int(source.params.get("limit") or config["default_collect_limit"])
        )
        errors: list[str] = []
        records: list[dict[str, Any]] = []
        requests = 0
        try:
            collector = get_collector(source.collector)
            result = collector.collect(source, effective_limit, ctx)
            records = result.records
            requests = result.requests
            errors = list(result.errors)
        except Exception as exc:  # collector bugs/network errors fail this source clearly
            errors.append(f"{type(exc).__name__}: {exc}")

        raw_file = out_dir / f"{source.id}.jsonl"
        write_jsonl(raw_file, records)
        if not records:
            status = "failed"
        elif errors:
            status = "partial"
        else:
            status = "ok"
        logger.info(
            "source %s: status=%s records=%d requests=%d errors=%d",
            source.id,
            status,
            len(records),
            requests,
            len(errors),
        )
        source_entries.append(
            {
                "id": source.id,
                "name": source.name,
                "url": source.url,
                "collector": source.collector,
                "language": source.language,
                "license": source.license,
                "license_url": source.license_url,
                "attribution": source.attribution,
                "terms_url": source.terms_url,
                "params": source.params,
                "requested_limit": effective_limit,
                "status": status,
                "records": len(records),
                "requests": requests,
                "raw_file": raw_file.name,
                "raw_sha256": sha256_file(raw_file),
                "errors": errors,
            }
        )

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "dataset": "71-AI",
        "date": date,
        "run_id": f"{date}T{started_at}",
        "started_at": started_at,
        "completed_at": utc_now(),
        "config_sha256": _config_sha256(config),
        "registry_sha256": sha256_file(resolve_path(config, "registry_path", root_path)),
        "user_agent": config["user_agent"],
        "sources": source_entries,
        "total_records": sum(entry["records"] for entry in source_entries),
        "failed_sources": [entry["id"] for entry in source_entries if entry["status"] == "failed"],
        "partial_sources": [entry["id"] for entry in source_entries if entry["status"] == "partial"],
    }
    write_json(out_dir / "manifest.json", manifest)
    return manifest


def clean_dataset(
    config: dict[str, Any],
    *,
    date: str | None = None,
    root: Path | str | None = None,
    registry: Registry | None = None,
) -> dict[str, Any]:
    """Clean raw records, write train/validation documents, and return the clean manifest."""
    root_path = Path(root) if root is not None else PROJECT_ROOT
    date = validate_date(date)
    registry = _resolve_registry(config, root_path, registry)
    raw_dir = raw_data_dir(config, date, root_path)
    raw_manifest_path = raw_dir / "manifest.json"
    if not raw_manifest_path.exists():
        raise PipelineError(f"raw manifest not found: {raw_manifest_path} (run collect first)")
    raw_manifest = read_json(raw_manifest_path)

    records: list[dict[str, Any]] = []
    for entry in raw_manifest.get("sources", []):
        raw_file = raw_dir / str(entry.get("raw_file") or f"{entry.get('id')}.jsonl")
        if not raw_file.exists():
            raise PipelineError(f"raw source file missing: {raw_file}")
        records.extend(read_jsonl(raw_file))

    documents, stats = clean_records(records, config, registry)
    out_dir = processed_data_dir(config, date, root_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    documents_path = out_dir / "documents.jsonl"
    train_path = out_dir / "train.jsonl"
    validation_path = out_dir / "validation.jsonl"
    write_jsonl(documents_path, documents)
    write_jsonl(train_path, [doc for doc in documents if doc["split"] == "train"])
    write_jsonl(validation_path, [doc for doc in documents if doc["split"] == "validation"])

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "dataset": "71-AI",
        "date": date,
        "processed_at": utc_now(),
        "pipeline_version": PIPELINE_VERSION,
        "raw_manifest_run_id": raw_manifest.get("run_id"),
        "raw_manifest_sha256": sha256_file(raw_manifest_path),
        "input_records": stats["input_records"],
        "kept_records": stats["kept_records"],
        "dropped_records": stats["dropped_records"],
        "drop_reasons": stats["drop_reasons"],
        "pii_redactions": stats["pii_redactions"],
        "documents_redacted": stats["documents_redacted"],
        "splits": stats["splits"],
        "languages": stats["languages"],
        "by_source": stats["by_source"],
        "records_sha256": sha256_file(documents_path),
        "train_sha256": sha256_file(train_path),
        "validation_sha256": sha256_file(validation_path),
        "config_sha256": _config_sha256(config),
    }
    write_json(out_dir / "clean_manifest.json", manifest)
    get_logger("71ai.clean").info(
        "clean: input=%d kept=%d dropped=%d reasons=%s",
        stats["input_records"],
        stats["kept_records"],
        stats["dropped_records"],
        stats["drop_reasons"],
    )
    return manifest


def validate_dataset(
    config: dict[str, Any],
    *,
    date: str | None = None,
    root: Path | str | None = None,
    registry: Registry | None = None,
) -> dict[str, Any]:
    """Validate processed documents and write validation_report.json."""
    root_path = Path(root) if root is not None else PROJECT_ROOT
    date = validate_date(date)
    registry = _resolve_registry(config, root_path, registry)
    raw_dir = raw_data_dir(config, date, root_path)
    processed_dir = processed_data_dir(config, date, root_path)
    documents_path = processed_dir / "documents.jsonl"
    clean_manifest_path = processed_dir / "clean_manifest.json"
    if not documents_path.exists() or not clean_manifest_path.exists():
        raise PipelineError(
            f"processed dataset not found in {processed_dir} (run clean first)"
        )
    clean_manifest = read_json(clean_manifest_path)
    documents = read_jsonl(documents_path)
    raw_manifest_path = raw_dir / "manifest.json"
    raw_manifest = read_json(raw_manifest_path) if raw_manifest_path.exists() else None
    train_path = processed_dir / "train.jsonl"
    validation_path = processed_dir / "validation.jsonl"
    train_documents = read_jsonl(train_path) if train_path.exists() else None
    validation_documents = read_jsonl(validation_path) if validation_path.exists() else None

    report = validate_dataset_records(
        documents,
        date=date,
        clean_manifest=clean_manifest,
        raw_manifest=raw_manifest,
        registry=registry,
        config=config,
        documents_sha256=sha256_file(documents_path),
        train_documents=train_documents,
        validation_documents=validation_documents,
        raw_dir=raw_dir if raw_manifest is not None else None,
    )
    report["provenance"]["config_sha256"] = _config_sha256(config)
    report["provenance"]["registry_sha256"] = sha256_file(
        resolve_path(config, "registry_path", root_path)
    )
    write_json(processed_dir / "validation_report.json", report)
    get_logger("71ai.validate").info(
        "validate: passed=%s documents=%d errors=%d warnings=%d",
        report["passed"],
        report["totals"]["documents"],
        len(report["errors"]),
        len(report["warnings"]),
    )
    return report


def build_report(
    config: dict[str, Any],
    *,
    date: str | None = None,
    root: Path | str | None = None,
) -> dict[str, Any]:
    """Build reports/dataset_stats.{json,md} from the validated processed dataset."""
    root_path = Path(root) if root is not None else PROJECT_ROOT
    date = validate_date(date)
    processed_dir = processed_data_dir(config, date, root_path)
    validation_path = processed_dir / "validation_report.json"
    if not validation_path.exists():
        raise PipelineError(
            f"validation report not found: {validation_path} (run validate_dataset first)"
        )
    validation = read_json(validation_path)
    reports_dir = resolve_path(config, "reports_dir", root_path)
    reports_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "schema_version": 1,
        "dataset": validation["dataset"],
        "dataset_version": validation["dataset_version"],
        "date": validation["date"],
        "generated_at": utc_now(),
        "pipeline_version": PIPELINE_VERSION,
        "documents_sha256": validation["provenance"]["documents_sha256"],
        "totals": validation["totals"],
        "languages": validation["languages"],
        "splits": validation["splits"],
        "sources": validation["sources"],
        "characters": validation["characters"],
        "duplicates": validation["duplicates"],
        "filtering": validation["filtering"],
        "collection": validation["collection"],
        "validation": {
            "passed": validation["passed"],
            "errors": validation["errors"],
            "warnings": validation["warnings"],
            "checks": validation["checks"],
        },
        "provenance": validation["provenance"],
        "reproducibility": {
            "config_sha256": validation["provenance"].get("config_sha256", ""),
            "registry_sha256": validation["provenance"].get("registry_sha256", ""),
            "commands": [
                "python scripts/validate_registry.py",
                f"python scripts/collect.py --date {date}",
                f"python scripts/clean.py --date {date}",
                f"python scripts/validate_dataset.py --date {date}",
                f"python scripts/build_report.py --date {date}",
            ],
        },
    }
    write_json(reports_dir / "dataset_stats.json", report)
    (reports_dir / "dataset_stats.md").write_text(render_markdown(report), encoding="utf-8")
    return report


def package_dataset(
    config: dict[str, Any],
    *,
    date: str | None = None,
    version: str | None = None,
    root: Path | str | None = None,
) -> dict[str, Any]:
    """Package a validated dataset into dist/<version>.tar.gz with checksums."""
    root_path = Path(root) if root is not None else PROJECT_ROOT
    date = validate_date(date)
    version = version or f"71-ai-dataset-{date}"
    if not version or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for ch in version):
        raise PipelineError(f"invalid release version: {version!r}")
    processed_dir = processed_data_dir(config, date, root_path)
    validation_path = processed_dir / "validation_report.json"
    clean_manifest_path = processed_dir / "clean_manifest.json"
    documents_path = processed_dir / "documents.jsonl"
    raw_manifest_path = raw_data_dir(config, date, root_path) / "manifest.json"
    for required in (validation_path, clean_manifest_path, documents_path, raw_manifest_path):
        if not required.exists():
            raise PipelineError(f"required file for packaging is missing: {required}")
    validation = read_json(validation_path)
    if not validation.get("passed"):
        raise PipelineError("dataset validation did not pass; refusing to package release")

    reports_report_path = resolve_path(config, "reports_dir", root_path) / "dataset_stats.json"
    report = read_json(reports_report_path) if reports_report_path.exists() else None
    if report is None:
        # Build the minimal report view needed for the dataset card.
        report = {
            "dataset": validation["dataset"],
            "dataset_version": validation["dataset_version"],
            "date": date,
            "totals": validation["totals"],
            "languages": validation["languages"],
            "sources": validation["sources"],
            "filtering": validation["filtering"],
            "validation": {"passed": validation["passed"]},
        }

    dist_dir = resolve_path(config, "dist_dir", root_path)
    dist_dir.mkdir(parents=True, exist_ok=True)
    release_dir = dist_dir / version
    if release_dir.exists():
        shutil.rmtree(release_dir)
    release_dir.mkdir(parents=True)

    shutil.copy2(documents_path, release_dir / "documents.jsonl")
    shutil.copy2(clean_manifest_path, release_dir / "clean_manifest.json")
    shutil.copy2(validation_path, release_dir / "validation_report.json")
    shutil.copy2(raw_manifest_path, release_dir / "collection_manifest.json")
    files = [
        "documents.jsonl",
        "clean_manifest.json",
        "validation_report.json",
        "collection_manifest.json",
    ]
    (release_dir / "README.md").write_text(
        render_dataset_card(report, version, files + ["README.md", "checksums.sha256"]),
        encoding="utf-8",
    )
    files.append("README.md")
    checksum_lines = [
        f"{sha256_file(release_dir / filename)}  {filename}" for filename in sorted(files)
    ]
    (release_dir / "checksums.sha256").write_text(
        "\n".join(checksum_lines) + "\n", encoding="utf-8"
    )

    archive_path = dist_dir / f"{version}.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(release_dir, arcname=version)
    archive_sha256 = sha256_file(archive_path)
    sha_path = dist_dir / f"{version}.tar.gz.sha256"
    sha_path.write_text(f"{archive_sha256}  {archive_path.name}\n", encoding="utf-8")
    return {
        "version": version,
        "date": date,
        "release_dir": str(release_dir),
        "archive": str(archive_path),
        "archive_sha256": archive_sha256,
        "sha256_file": str(sha_path),
        "documents_sha256": validation["provenance"]["documents_sha256"],
    }
