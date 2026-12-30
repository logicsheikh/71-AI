"""Markdown rendering for dataset statistics reports and release cards."""

from __future__ import annotations

from typing import Any


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _fmt_int(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def render_markdown(report: dict[str, Any]) -> str:
    """Render reports/dataset_stats.json as a human-readable Markdown report."""
    totals = report["totals"]
    validation = report["validation"]
    languages = report["languages"]
    splits = report["splits"]
    filtering = report["filtering"]
    duplicates = report["duplicates"]
    characters = report["characters"]
    provenance = report["provenance"]
    reproducibility = report["reproducibility"]

    lines: list[str] = []
    lines.append(f"# 71-AI Dataset Statistics Report — {report['dataset_version']}")
    lines.append("")
    lines.append(f"- **Dataset:** {report['dataset']}")
    lines.append(f"- **Version:** `{report['dataset_version']}`")
    lines.append(f"- **Collection date (UTC):** {report['date']}")
    lines.append(f"- **Report generated (UTC):** {report['generated_at']}")
    lines.append(f"- **Validation:** {'PASSED' if validation['passed'] else 'FAILED'}")
    lines.append(f"- **Documents SHA-256:** `{provenance['documents_sha256']}`")
    lines.append("")

    lines.append("## Summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | ---: |")
    lines.append(f"| Documents | {_fmt_int(totals['documents'])} |")
    lines.append(f"| Characters | {_fmt_int(totals['characters'])} |")
    lines.append(f"| Words | {_fmt_int(totals['words'])} |")
    lines.append(f"| Approx. tokens (chars / 4) | {_fmt_int(totals['approx_tokens'])} |")
    lines.append(f"| Raw records collected | {_fmt_int(filtering['input_records'])} |")
    lines.append(f"| Records dropped during cleaning | {_fmt_int(filtering['dropped_records'])} |")
    lines.append("")
    lines.append(
        f"> Token count is a rough estimate (`{totals['approx_tokens_note']}`). "
        "Exact token counts will be reported after the custom tokenizer is trained in Phase 5."
    )
    lines.append("")

    lines.append("## Language distribution")
    lines.append("")
    lines.append("| Language | Documents | Share | Characters |")
    lines.append("| --- | ---: | ---: | ---: |")
    for language, stats in languages.items():
        lines.append(
            f"| `{language}` | {_fmt_int(stats['documents'])} | {_pct(stats['share'])} | {_fmt_int(stats['characters'])} |"
        )
    lines.append("")

    lines.append("## Train / validation splits")
    lines.append("")
    lines.append("| Split | Documents | Share |")
    lines.append("| --- | ---: | ---: |")
    for split_name in ("train", "validation"):
        stats = splits[split_name]
        lines.append(f"| {split_name} | {_fmt_int(stats['documents'])} | {_pct(stats['share'])} |")
    lines.append("")
    lines.append(
        f"Leakage check across split files: **{'run' if splits.get('leakage_checked') else 'not run (no split files)'}**. "
        "Splits are assigned deterministically from the content hash with the seed in `configs/dataset.json`."
    )
    lines.append("")

    lines.append("## Source breakdown")
    lines.append("")
    lines.append("| Source | Language | License | Documents | Share | Characters |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: |")
    sources = report["sources"]
    source_items = sorted(sources.values() if isinstance(sources, dict) else sources, key=lambda item: (-int(item.get("documents", 0)), item.get("id", "")))
    for source in source_items:
        lines.append(
            f"| `{source['id']}`<br>{source['name']} | `{source['language']}` | {source['license']} | "
            f"{_fmt_int(source['documents'])} | {_pct(source.get('share_of_documents', 0.0))} | {_fmt_int(source['characters'])} |"
        )
    lines.append("")
    lines.append("Attribution and license URLs for each source are recorded in `dataset/sources/registry.json` and on every processed document.")
    lines.append("")

    lines.append("## Filtering statistics")
    lines.append("")
    lines.append("| Stage / reason | Records |")
    lines.append("| --- | ---: |")
    lines.append(f"| Input records | {_fmt_int(filtering['input_records'])} |")
    lines.append(f"| Kept documents | {_fmt_int(filtering['kept_records'])} |")
    lines.append(f"| Dropped (total) | {_fmt_int(filtering['dropped_records'])} |")
    drop_reasons = filtering.get("drop_reasons") or {}
    for reason, count in sorted(drop_reasons.items(), key=lambda item: (-int(item[1]), item[0])):
        lines.append(f"| ↳ dropped: `{reason}` | {_fmt_int(count)} |")
    lines.append("")

    lines.append("## PII redaction")
    lines.append("")
    pii = filtering.get("pii_redactions") or {}
    lines.append(f"- Documents with redactions: **{_fmt_int(filtering.get('documents_redacted', 0))}**")
    lines.append(f"- Email addresses redacted: **{_fmt_int(pii.get('email', 0))}**")
    lines.append(f"- Phone numbers redacted: **{_fmt_int(pii.get('phone', 0))}**")
    lines.append("")

    lines.append("## Duplicates")
    lines.append("")
    lines.append(f"- Exact duplicates removed during cleaning: **{_fmt_int(duplicates.get('raw_exact_duplicates_removed', 0))}**")
    lines.append(f"- Near duplicates removed during cleaning: **{_fmt_int(duplicates.get('raw_near_duplicates_removed', 0))}**")
    lines.append(f"- Duplicate content hashes in processed output: **{_fmt_int(duplicates.get('duplicate_content_hashes', 0))}**")
    lines.append(f"- Duplicate IDs in processed output: **{_fmt_int(duplicates.get('duplicate_ids', 0))}**")
    lines.append("")

    lines.append("## Document length (characters)")
    lines.append("")
    lines.append("| Min | Median | Mean | Max |")
    lines.append("| ---: | ---: | ---: | ---: |")
    lines.append(
        f"| {_fmt_int(characters['min'])} | {_fmt_int(characters['median'])} | "
        f"{characters['mean']} | {_fmt_int(characters['max'])} |"
    )
    lines.append("")

    lines.append("## Validation checks")
    lines.append("")
    lines.append("| Check | Status | Details |")
    lines.append("| --- | --- | --- |")
    for check in validation["checks"]:
        status = "PASS" if check["status"] == "pass" else "FAIL" if check["status"] == "fail" else "WARN"
        details = str(check.get("details", "")).replace("|", "\\|")
        lines.append(f"| `{check['id']}` — {check['description']} | {status} | {details} |")
    lines.append("")
    if validation.get("errors"):
        lines.append("**Errors:**")
        lines.append("")
        for error in validation["errors"]:
            lines.append(f"- {error}")
        lines.append("")
    if validation.get("warnings"):
        lines.append("**Warnings:**")
        lines.append("")
        for warning in validation["warnings"]:
            lines.append(f"- {warning}")
        lines.append("")

    lines.append("## Reproducibility")
    lines.append("")
    lines.append(f"- Registry SHA-256: `{reproducibility.get('registry_sha256', '')}`")
    lines.append(f"- Config SHA-256: `{reproducibility.get('config_sha256', '')}`")
    lines.append(f"- Raw collection run ID: `{provenance.get('raw_manifest', '')}`")
    lines.append("- Commands:")
    lines.append("")
    lines.append("```bash")
    for command in reproducibility.get("commands", []):
        lines.append(command)
    lines.append("```")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        "This report is generated from `data/processed/<date>/validation_report.json` and "
        "`data/processed/<date>/clean_manifest.json` by `scripts/build_report.py`. "
        "Raw and processed datasets are stored as workflow artifacts, not in Git."
    )
    lines.append("")
    return "\n".join(lines)


def render_dataset_card(report: dict[str, Any], version: str, files: list[str]) -> str:
    """Render the README included inside a packaged dataset release."""
    totals = report["totals"]
    filtering = report["filtering"]
    lines = [
        f"# {version}",
        "",
        "A small, validated, reproducible slice of the 71-AI dataset collected from approved public sources.",
        "",
        f"- **Collection date (UTC):** {report['date']}",
        f"- **Documents:** {_fmt_int(totals['documents'])}",
        f"- **Characters:** {_fmt_int(totals['characters'])}",
        f"- **Words:** {_fmt_int(totals['words'])}",
        f"- **Validation:** {'PASSED' if report['validation']['passed'] else 'FAILED'}",
        "",
        "## Language distribution",
        "",
        "| Language | Documents | Share |",
        "| --- | ---: | ---: |",
    ]
    for language, stats in report["languages"].items():
        lines.append(f"| `{language}` | {_fmt_int(stats['documents'])} | {_pct(stats['share'])} |")
    lines += [
        "",
        "## Sources and licensing",
        "",
        "| Source | Language | License | License URL | Attribution | Documents |",
        "| --- | --- | --- | --- | --- | ---: |",
    ]
    for source in sorted(report["sources"].values(), key=lambda item: item["id"]):
        lines.append(
            f"| `{source['id']}` | `{source['language']}` | {source['license']} | "
            f"{source['license_url']} | {source['attribution']} | {_fmt_int(source['documents'])} |"
        )
    lines += [
        "",
        "Each document keeps `source_id`, `source_url`, `license`, `license_url`, `attribution`, and `collected_at`.",
        "Redistribution and reuse must respect the license of each source.",
        "",
        "## Files",
        "",
    ]
    for filename in files:
        lines.append(f"- `{filename}`")
    lines += [
        "",
        "Verify integrity with:",
        "",
        "```bash",
        "sha256sum -c checksums.sha256",
        "```",
        "",
        "## Processing summary",
        "",
        f"- Raw records collected: {_fmt_int(filtering['input_records'])}",
        f"- Kept documents: {_fmt_int(filtering['kept_records'])}",
        f"- Dropped records: {_fmt_int(filtering['dropped_records'])}",
        f"- PII redactions: {filtering.get('documents_redacted', 0)} documents",
        "",
        "This is an initial small collection slice for pipeline validation and tokenizer development; "
        "it is not the full final training corpus.",
        "",
    ]
    return "\n".join(lines)
