import json
from pathlib import Path

from app.core.source import IntelligenceSource


DEFAULT_SOURCE_PATH = Path("config/sources.json")


class SourceRegistryError(RuntimeError):
    pass


def load_sources(
    source_path: Path = DEFAULT_SOURCE_PATH,
) -> list[IntelligenceSource]:
    if not source_path.exists():
        raise SourceRegistryError(
            f"Source registry not found: {source_path}"
        )

    try:
        with source_path.open("r", encoding="utf-8-sig") as file:
            raw_sources = json.load(file)
    except json.JSONDecodeError as error:
        raise SourceRegistryError(
            f"Invalid source registry JSON: {error}"
        ) from error

    if not isinstance(raw_sources, list):
        raise SourceRegistryError(
            "Source registry must contain a JSON list."
        )

    sources = []
    source_ids = set()

    for index, raw_source in enumerate(raw_sources, start=1):
        if not isinstance(raw_source, dict):
            raise SourceRegistryError(
                f"Source entry {index} must be a JSON object."
            )

        try:
            source = IntelligenceSource(**raw_source)
        except (TypeError, ValueError) as error:
            raise SourceRegistryError(
                f"Invalid source entry {index}: {error}"
            ) from error

        if source.id in source_ids:
            raise SourceRegistryError(
                f"Duplicate source ID: {source.id}"
            )

        source_ids.add(source.id)
        sources.append(source)

    return sources


def get_enabled_sources(
    source_path: Path = DEFAULT_SOURCE_PATH,
) -> list[IntelligenceSource]:
    return [
        source
        for source in load_sources(source_path)
        if source.enabled
    ]
