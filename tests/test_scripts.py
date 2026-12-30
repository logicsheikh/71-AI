from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

from dataset.io_utils import read_json, read_jsonl, sha256_file, write_json, write_jsonl
from tests.helpers import make_source_text

ROOT = Path(__file__).resolve().parent.parent
DATE = "2026-12-30"


def _run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_validate_registry_cli_passes_on_repository_registry():
    result = _run("validate_registry.py")
    assert result.returncode == 0, result.stderr
    assert "registry OK: 4 source(s)" in result.stdout


def test_validate_registry_cli_reports_failures(tmp_path):
    bad = tmp_path / "registry.json"
    bad.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "sources": [
                    {
                        "id": "bad-source",
                        "name": "Bad",
                        "url": "http://insecure.example",
                        "collector": "missing",
                        "language": "fr",
                        "license": "PROPRIETARY",
                        "license_url": "http://insecure.example/license",
                        "attribution": "",
                        "enabled": False,
                        "params": {},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    result = _run("validate_registry.py", "--registry", str(bad))
    assert result.returncode == 1
    assert "registry validation failed" in result.stderr
    assert "https://" in result.stderr
    assert "language must be one of" in result.stderr
    assert "at least one source must be enabled" in result.stderr


def test_collect_cli_reports_unknown_collector_and_returns_nonzero(tmp_path):
    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "sources": [
                    {
                        "id": "broken-source",
                        "name": "Broken",
                        "url": "https://example.org/dataset",
                        "collector": "no_such_collector",
                        "language": "en",
                        "license": "MIT",
                        "license_url": "https://opensource.org/license/mit",
                        "attribution": "Example",
                        "enabled": True,
                        "params": {"dataset": "x", "config": "y", "split": "train", "limit": 1},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    config = copy.deepcopy(read_json(ROOT / "configs" / "dataset.json"))
    config["registry_path"] = str(registry)
    config["data_dir"] = str(tmp_path / "data")
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    result = _run("collect.py", "--config", str(config_path), "--date", DATE)
    assert result.returncode == 1
    assert "broken-source: status=failed records=0" in result.stdout
    assert "unknown collector" in result.stderr
    manifest = read_json(tmp_path / "data" / "raw" / DATE / "manifest.json")
    assert manifest["failed_sources"] == ["broken-source"]


def test_cli_scripts_report_missing_inputs_cleanly(tmp_path):
    config = copy.deepcopy(read_json(ROOT / "configs" / "dataset.json"))
    config["registry_path"] = str(ROOT / "dataset" / "sources" / "registry.json")
    config["data_dir"] = str(tmp_path / "data")
    config["reports_dir"] = str(tmp_path / "reports")
    config["dist_dir"] = str(tmp_path / "dist")
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    clean = _run("clean.py", "--config", str(config_path), "--date", DATE)
    assert clean.returncode == 1
    assert "raw manifest not found" in clean.stderr

    validate = _run("validate_dataset.py", "--config", str(config_path), "--date", DATE)
    assert validate.returncode == 1
    assert "processed dataset not found" in validate.stderr

    report = _run("build_report.py", "--config", str(config_path), "--date", DATE)
    assert report.returncode == 1
    assert "validation report not found" in report.stderr

    package = _run("package_dataset.py", "--config", str(config_path), "--date", DATE)
    assert package.returncode == 1
    assert "missing" in package.stderr


def _write_prefab_raw_data(data_dir: Path, registry) -> None:
    raw_dir = data_dir / "raw" / DATE
    raw_dir.mkdir(parents=True)
    sources = []
    for variant, source in enumerate(registry.enabled()):
        records = []
        for index in range(2):
            text = make_source_text(
                source,
                variant=variant * 10 + index * 3,
                words=40 + index,
                suffix=f"unique sample {index}",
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
                    "title": f"{source.id} sample {index}",
                    "url": f"https://example.org/{source.id}/{index}",
                    "text": text,
                    "collected_at": "2026-12-30T00:00:00Z",
                }
            )
        raw_file = raw_dir / f"{source.id}.jsonl"
        write_jsonl(raw_file, records)
        sources.append(
            {
                "id": source.id,
                "status": "ok",
                "records": len(records),
                "requests": 1,
                "raw_file": raw_file.name,
                "raw_sha256": sha256_file(raw_file),
            }
        )
    manifest = {
        "schema_version": 1,
        "dataset": "71-AI",
        "date": DATE,
        "run_id": f"{DATE}Tprefab",
        "sources": sources,
        "total_records": sum(entry["records"] for entry in sources),
        "failed_sources": [],
        "partial_sources": [],
    }
    write_json(raw_dir / "manifest.json", manifest)


def test_cli_clean_validate_report_package_end_to_end(tmp_path, registry):
    config = copy.deepcopy(read_json(ROOT / "configs" / "dataset.json"))
    config["registry_path"] = str(ROOT / "dataset" / "sources" / "registry.json")
    config["data_dir"] = str(tmp_path / "data")
    config["reports_dir"] = str(tmp_path / "reports")
    config["dist_dir"] = str(tmp_path / "dist")
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    _write_prefab_raw_data(tmp_path / "data", registry)

    clean = _run("clean.py", "--config", str(config_path), "--date", DATE)
    assert clean.returncode == 0, clean.stderr
    assert "cleaned 8 raw record(s) -> 8 document(s)" in clean.stdout
    processed = tmp_path / "data" / "processed" / DATE
    assert len(read_jsonl(processed / "documents.jsonl")) == 8

    validate = _run("validate_dataset.py", "--config", str(config_path), "--date", DATE)
    assert validate.returncode == 0, validate.stderr + validate.stdout
    assert "validation PASSED" in validate.stdout
    assert "FAIL" not in validate.stdout

    report = _run("build_report.py", "--config", str(config_path), "--date", DATE)
    assert report.returncode == 0, report.stderr
    assert (tmp_path / "reports" / "dataset_stats.md").exists()
    stats = read_json(tmp_path / "reports" / "dataset_stats.json")
    assert stats["totals"]["documents"] == 8
    assert stats["validation"]["passed"] is True
    assert stats["dataset_version"] == f"71-ai-dataset-{DATE}"

    package = _run(
        "package_dataset.py", "--config", str(config_path), "--date", DATE
    )
    assert package.returncode == 0, package.stderr
    payload = json.loads(package.stdout)
    assert payload["version"] == f"71-ai-dataset-{DATE}"
    assert Path(payload["archive"]).exists()
    assert Path(payload["sha256_file"]).exists()
    assert payload["archive_sha256"] == sha256_file(payload["archive"])
