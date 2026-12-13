from __future__ import annotations

from dataclasses import asdict, dataclass


VALID_LOCATION_TYPES = {
    "COORDINATES",
    "COUNTRY",
    "REGION",
    "SOURCE_ASSOCIATION",
}

VALID_CONFIDENCE_LEVELS = {
    "EXACT",
    "EXPLICIT",
    "FALLBACK",
}


@dataclass(frozen=True, slots=True)
class LocationRecord:
    name: str
    location_type: str
    latitude: float
    longitude: float
    confidence: str
    evidence: str

    def __post_init__(self):
        clean_name = " ".join(
            str(self.name or "").split()
        ).strip()

        location_type = str(
            self.location_type or ""
        ).strip().upper()

        confidence = str(
            self.confidence or ""
        ).strip().upper()

        evidence = " ".join(
            str(self.evidence or "").split()
        ).strip()

        latitude = float(self.latitude)
        longitude = float(self.longitude)

        if not clean_name:
            raise ValueError(
                "Location name cannot be empty."
            )

        if location_type not in VALID_LOCATION_TYPES:
            raise ValueError(
                "Unsupported location type: "
                + location_type
            )

        if confidence not in VALID_CONFIDENCE_LEVELS:
            raise ValueError(
                "Unsupported confidence level: "
                + confidence
            )

        if not -90.0 <= latitude <= 90.0:
            raise ValueError(
                "Latitude must be between -90 and 90."
            )

        if not -180.0 <= longitude <= 180.0:
            raise ValueError(
                "Longitude must be between -180 and 180."
            )

        if not evidence:
            raise ValueError(
                "Location evidence cannot be empty."
            )

        object.__setattr__(
            self,
            "name",
            clean_name,
        )
        object.__setattr__(
            self,
            "location_type",
            location_type,
        )
        object.__setattr__(
            self,
            "confidence",
            confidence,
        )
        object.__setattr__(
            self,
            "evidence",
            evidence,
        )
        object.__setattr__(
            self,
            "latitude",
            latitude,
        )
        object.__setattr__(
            self,
            "longitude",
            longitude,
        )

    def to_dictionary(self):
        return asdict(self)
