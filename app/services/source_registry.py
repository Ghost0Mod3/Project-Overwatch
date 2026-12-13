import json
import os
import tempfile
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

def save_sources(
    sources: list[IntelligenceSource],
    source_path: Path = DEFAULT_SOURCE_PATH,
) -> None:
    source_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    source_ids: set[str] = set()
    serialized_sources: list[dict] = []

    for index, source in enumerate(sources, start=1):
        if not isinstance(source, IntelligenceSource):
            raise SourceRegistryError(
                f"Source {index} is not an IntelligenceSource."
            )

        if source.id in source_ids:
            raise SourceRegistryError(
                f"Duplicate source ID: {source.id}"
            )

        source_ids.add(source.id)

        serialized_sources.append(
            {
                "id": source.id,
                "name": source.name,
                "url": source.url,
                "category": source.category,
                "region": source.region,
                "source_type": source.source_type,
                "enabled": source.enabled,
            }
        )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            delete=False,
            dir=source_path.parent,
            prefix=source_path.name + ".",
            suffix=".tmp",
        ) as temporary_file:
            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                serialized_sources,
                temporary_file,
                indent=2,
                ensure_ascii=False,
            )

            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(
                temporary_file.fileno()
            )

        temporary_path.replace(source_path)

    except OSError as error:
        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink(
                missing_ok=True
            )

        raise SourceRegistryError(
            f"Unable to save source registry: {error}"
        ) from error


def update_source_enabled(
    source_id: str,
    enabled: bool,
    source_path: Path = DEFAULT_SOURCE_PATH,
) -> list[IntelligenceSource]:
    sources = load_sources(source_path)

    updated_sources: list[IntelligenceSource] = []
    source_found = False

    for source in sources:
        if source.id == source_id:
            source_found = True

            source = IntelligenceSource(
                id=source.id,
                name=source.name,
                url=source.url,
                category=source.category,
                region=source.region,
                source_type=source.source_type,
                enabled=bool(enabled),
            )

        updated_sources.append(source)

    if not source_found:
        raise SourceRegistryError(
            f"Unknown source ID: {source_id}"
        )

    save_sources(
        updated_sources,
        source_path,
    )

    return updated_sources


