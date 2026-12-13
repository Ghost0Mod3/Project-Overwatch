from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IntelligenceSource:
    id: str
    name: str
    url: str
    category: str
    region: str
    source_type: str
    enabled: bool = True

    def __post_init__(self):
        if not self.id.strip():
            raise ValueError("Source ID cannot be empty.")

        if not self.name.strip():
            raise ValueError("Source name cannot be empty.")

        if not self.url.startswith(("https://", "http://")):
            raise ValueError(
                f"Source URL must use HTTP or HTTPS: {self.name}"
            )
