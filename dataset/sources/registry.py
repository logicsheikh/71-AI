"""Loading and querying the approved dataset source registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..io_utils import read_json


class RegistryError(ValueError):
    """Raised when the source registry cannot be parsed."""


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    url: str
    collector: str
    language: str
    license: str
    license_url: str = ""
    attribution: str = ""
    terms_url: str = ""
    enabled: bool = True
    params: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Source":
        if not isinstance(data, dict):
            raise RegistryError("source entry must be an object")
        missing = [
            key
            for key in (
                "id",
                "name",
                "url",
                "collector",
                "language",
                "license",
                "license_url",
                "attribution",
                "enabled",
                "params",
            )
            if key not in data
        ]
        if missing:
            raise RegistryError(f"source entry {data.get('id', '<unknown>')!r} missing keys: {', '.join(missing)}")
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            url=str(data["url"]),
            collector=str(data["collector"]),
            language=str(data["language"]),
            license=str(data["license"]),
            license_url=str(data["license_url"]),
            attribution=str(data["attribution"]),
            terms_url=str(data.get("terms_url", "")),
            enabled=bool(data["enabled"]),
            params=dict(data["params"]),
        )


@dataclass(frozen=True)
class Registry:
    schema_version: int
    sources: tuple[Source, ...]

    def enabled(self) -> list[Source]:
        return [source for source in self.sources if source.enabled]

    def by_id(self, source_id: str) -> Source:
        for source in self.sources:
            if source.id == source_id:
                return source
        raise RegistryError(f"unknown source id: {source_id}")

    def select(self, source_ids: list[str] | None = None) -> list[Source]:
        """Select sources by id, or all enabled sources when ids is None/empty."""
        if not source_ids:
            return self.enabled()
        selected: list[Source] = []
        for source_id in source_ids:
            source = self.by_id(source_id)
            if not source.enabled:
                raise RegistryError(f"source is disabled and cannot be collected: {source_id}")
            selected.append(source)
        return selected


def load_registry(path: Path | str) -> Registry:
    """Parse a registry file. Raises RegistryError on malformed structure."""
    path = Path(path)
    if not path.exists():
        raise RegistryError(f"registry file not found: {path}")
    document = read_json(path)
    if not isinstance(document, dict):
        raise RegistryError("registry must be a JSON object")
    schema_version = document.get("schema_version")
    if schema_version != 1:
        raise RegistryError("registry schema_version must be 1")
    raw_sources = document.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise RegistryError("registry sources must be a non-empty list")
    return Registry(schema_version=1, sources=tuple(Source.from_dict(item) for item in raw_sources))


def load_registry_document(path: Path | str) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise RegistryError(f"registry file not found: {path}")
    document = read_json(path)
    if not isinstance(document, dict):
        raise RegistryError("registry must be a JSON object")
    return document
