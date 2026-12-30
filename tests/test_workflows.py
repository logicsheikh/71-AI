from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
CURRENT_WORKFLOWS = [
    "tests.yml",
    "dataset-collect.yml",
    "dataset-clean.yml",
    "dataset-validate.yml",
    "dataset-release.yml",
]
FUTURE_WORKFLOWS = [
    "tokenizer-train.yml",
    "model-pretrain.yml",
    "model-evaluate.yml",
    "model-release.yml",
]
PINNED_ACTION_RE = re.compile(r"^\s*uses:\s*([^@\s]+)@([0-9a-f]{40})\s+#\s+v\d+\.\d+\.\d+\s*$")
SECRET_LITERAL_RE = re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,})")


def _text(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def test_only_implemented_phase_workflows_exist():
    present = sorted(path.name for path in WORKFLOWS.glob("*.yml"))
    assert present == sorted(CURRENT_WORKFLOWS)
    for name in FUTURE_WORKFLOWS:
        assert not (WORKFLOWS / name).exists(), f"{name} must not exist before its scripts are tested"


def test_all_workflows_support_manual_dispatch_and_declare_permissions():
    for name in CURRENT_WORKFLOWS:
        text = _text(name)
        assert "workflow_dispatch:" in text, name
        assert re.search(r"^permissions:\s*$", text, re.MULTILINE), name
        assert "permissions: write-all" not in text, name
        assert "pull_request_target" not in text, name


def test_permissions_are_least_privilege():
    for name in CURRENT_WORKFLOWS:
        text = _text(name)
        block = text.split("\npermissions:\n", 1)[1].split("\n\n", 1)[0]
        for line in block.strip().splitlines():
            key, _, value = line.strip().partition(":")
            assert key in {"contents", "actions", "checks"}, (name, key)
            assert value.strip() in {"read", "write"}, (name, line)
        if name in {"tests.yml", "dataset-collect.yml", "dataset-clean.yml"}:
            assert "contents: read" in block, name
        if name in {"dataset-validate.yml", "dataset-release.yml"}:
            assert "contents: write" in block, name


def test_all_actions_are_pinned_to_reviewed_commit_shas():
    for name in CURRENT_WORKFLOWS:
        text = _text(name)
        uses_lines = [line for line in text.splitlines() if line.strip().startswith("uses:")]
        assert uses_lines, name
        for line in uses_lines:
            assert PINNED_ACTION_RE.match(line), (name, line)


def test_no_hardcoded_secrets_or_tokens():
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text(encoding="utf-8")
        assert not SECRET_LITERAL_RE.search(text), path.name
        assert "password:" not in text.lower(), path.name
        assert "api_key" not in text.lower(), path.name
    for name in ("dataset-clean.yml", "dataset-validate.yml", "dataset-release.yml"):
        text = _text(name)
        if "download-artifact" in text:
            assert "github-token: ${{ secrets.GITHUB_TOKEN }}" in text, name


def test_workflows_upload_artifacts_and_use_python_312():
    for name in CURRENT_WORKFLOWS:
        text = _text(name)
        assert 'python-version: "3.12"' in text, name
    for name in (
        "dataset-collect.yml",
        "dataset-clean.yml",
        "dataset-validate.yml",
        "dataset-release.yml",
    ):
        text = _text(name)
        assert "actions/upload-artifact@" in text, name
        assert "if-no-files-found: error" in text, name
    assert "pytest" in _text("tests.yml")
    assert "scripts/validate_registry.py" in _text("tests.yml")


def test_workflows_never_commit_datasets_or_checkpoints():
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text(encoding="utf-8")
        for command in re.findall(r"git add [^\n]+", text):
            assert command.strip() in {"git add reports"}, (path.name, command)
        assert "git push --force" not in text
        assert "data/raw" not in text.split("git add", 1)[-1] if "git add" in text else True
