from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from app.services.location_enricher import LocationEnricher

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QBrush,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget


APP_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_GEOJSON_PATH = (
    APP_ROOT / "resources" / "world.geojson"
)


REGION_COORDINATES = {
    "UNITED STATES": (-98.0, 39.0),
    "NORTH AMERICA": (-105.0, 45.0),
    "EUROPE": (15.0, 50.0),
    "UKRAINE": (31.2, 48.4),
    "RUSSIA": (90.0, 60.0),
    "TAIWAN": (121.0, 23.7),
    "ASIA-PACIFIC": (125.0, 20.0),
    "MIDDLE EAST": (44.0, 29.0),
    "ATLANTIC": (-40.0, 25.0),
    "PACIFIC": (-150.0, 10.0),
}


@dataclass(slots=True)
class MapMarker:
    region: str
    longitude: float
    latitude: float
    count: int
    articles: list
    location_type: str = "REGION"
    confidence: str = "FALLBACK"
    evidence: str = ""


class OperationsMapWidget(QWidget):
    marker_selected = Signal(object)
    map_error = Signal(str)
    map_loaded = Signal(int)

    def __init__(
        self,
        geojson_path=DEFAULT_GEOJSON_PATH,
        parent=None,
    ):
        super().__init__(parent)

        self.geojson_path = Path(
            geojson_path
        )
        self.country_paths = []
        self.markers = []

        self.location_enricher = LocationEnricher(
            self.geojson_path
        )
        self.unlocated_articles = []

        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self.drag_origin = None
        self.selected_region = ""

        self.setMinimumSize(640, 380)
        self.setMouseTracking(True)
        self.setCursor(
            Qt.CursorShape.OpenHandCursor
        )

        self.load_geojson()

    def load_geojson(self):
        if not self.geojson_path.exists():
            self.map_error.emit(
                f"Map data not found: "
                f"{self.geojson_path}"
            )
            return

        try:
            data = json.loads(
                self.geojson_path.read_text(
                    encoding="utf-8-sig"
                )
            )
        except (
            OSError,
            json.JSONDecodeError,
        ) as error:
            self.map_error.emit(
                f"Unable to load map data: "
                f"{error}"
            )
            return

        if (
            data.get("type")
            != "FeatureCollection"
        ):
            self.map_error.emit(
                "Map data is not a "
                "GeoJSON FeatureCollection."
            )
            return

        parsed_paths = []

        for feature in data.get(
            "features",
            [],
        ):
            geometry = (
                feature.get("geometry")
                or {}
            )

            geometry_type = geometry.get(
                "type"
            )

            coordinates = geometry.get(
                "coordinates"
            ) or []

            if geometry_type == "Polygon":
                polygons = [coordinates]
            elif geometry_type == "MultiPolygon":
                polygons = coordinates
            else:
                continue

            for polygon in polygons:
                for ring in polygon:
                    if len(ring) < 3:
                        continue

                    normalized_ring = []

                    for coordinate in ring:
                        if (
                            not isinstance(
                                coordinate,
                                list,
                            )
                            or len(coordinate) < 2
                        ):
                            continue

                        try:
                            longitude = float(
                                coordinate[0]
                            )
                            latitude = float(
                                coordinate[1]
                            )
                        except (
                            TypeError,
                            ValueError,
                        ):
                            continue

                        normalized_ring.append(
                            (
                                longitude,
                                latitude,
                            )
                        )

                    if len(
                        normalized_ring
                    ) >= 3:
                        parsed_paths.append(
                            normalized_ring
                        )

        self.country_paths = parsed_paths

        self.map_loaded.emit(
            len(self.country_paths)
        )

        self.update()

    def set_articles(self, articles):
        grouped = {}
        self.unlocated_articles = []

        for article in articles:
            locations = (
                self.location_enricher
                .enrich_article(article)
            )

            if not locations:
                self.unlocated_articles.append(
                    article
                )
                continue

            for location in locations:
                key = (
                    location.name.casefold(),
                    round(
                        location.latitude,
                        4,
                    ),
                    round(
                        location.longitude,
                        4,
                    ),
                )

                entry = grouped.setdefault(
                    key,
                    {
                        "name": location.name,
                        "latitude": (
                            location.latitude
                        ),
                        "longitude": (
                            location.longitude
                        ),
                        "location_type": (
                            location.location_type
                        ),
                        "confidence": (
                            location.confidence
                        ),
                        "evidence": (
                            location.evidence
                        ),
                        "articles": [],
                        "article_ids": set(),
                    },
                )

                article_id = id(article)

                if (
                    article_id
                    not in entry["article_ids"]
                ):
                    entry["article_ids"].add(
                        article_id
                    )
                    entry["articles"].append(
                        article
                    )

                # Explicit article evidence should replace a weaker
                # source-association fallback for the same location.
                if (
                    location.confidence
                    == "EXPLICIT"
                    and entry["confidence"]
                    != "EXPLICIT"
                ):
                    entry["location_type"] = (
                        location.location_type
                    )
                    entry["confidence"] = (
                        location.confidence
                    )
                    entry["evidence"] = (
                        location.evidence
                    )

        self.markers = []

        for entry in grouped.values():
            self.markers.append(
                MapMarker(
                    region=entry["name"],
                    longitude=entry[
                        "longitude"
                    ],
                    latitude=entry[
                        "latitude"
                    ],
                    count=len(
                        entry["articles"]
                    ),
                    articles=list(
                        entry["articles"]
                    ),
                    location_type=entry[
                        "location_type"
                    ],
                    confidence=entry[
                        "confidence"
                    ],
                    evidence=entry[
                        "evidence"
                    ],
                )
            )

        self.markers.sort(
            key=lambda marker: (
                marker.confidence
                != "EXPLICIT",
                -marker.count,
                marker.region.casefold(),
            )
        )

        self.update()

    def reset_view(self):
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self.selected_region = ""
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing,
            True,
        )

        painter.fillRect(
            self.rect(),
            QColor("#030000"),
        )

        self.draw_grid(painter)
        self.draw_world(painter)
        self.draw_markers(painter)
        self.draw_overlay(painter)

        painter.end()

    def draw_grid(self, painter):
        painter.setPen(
            QPen(
                QColor("#1D090D"),
                1,
            )
        )

        for longitude in range(
            -180,
            181,
            30,
        ):
            painter.drawLine(
                self.project(
                    longitude,
                    85,
                ),
                self.project(
                    longitude,
                    -85,
                ),
            )

        for latitude in range(
            -60,
            61,
            30,
        ):
            painter.drawLine(
                self.project(
                    -180,
                    latitude,
                ),
                self.project(
                    180,
                    latitude,
                ),
            )

        painter.setPen(
            QPen(
                QColor("#54242C"),
                1,
            )
        )

        painter.drawLine(
            self.project(-180, 0),
            self.project(180, 0),
        )

        painter.drawLine(
            self.project(0, 85),
            self.project(0, -85),
        )

    def draw_world(self, painter):
        outline_pen = QPen(
            QColor("#D7B282"),
            1,
        )
        outline_pen.setCosmetic(True)

        painter.setPen(outline_pen)
        painter.setBrush(
            QBrush(
                QColor("#080304")
            )
        )

        for ring in self.country_paths:
            path = QPainterPath()

            first = self.project(
                ring[0][0],
                ring[0][1],
            )
            path.moveTo(first)

            previous_longitude = (
                ring[0][0]
            )

            for (
                longitude,
                latitude,
            ) in ring[1:]:
                if abs(
                    longitude
                    - previous_longitude
                ) > 180:
                    break

                path.lineTo(
                    self.project(
                        longitude,
                        latitude,
                    )
                )

                previous_longitude = (
                    longitude
                )

            path.closeSubpath()
            painter.drawPath(path)

    def draw_markers(self, painter):
        for marker in self.markers:
            position = self.project(
                marker.longitude,
                marker.latitude,
            )

            radius = min(
                18.0,
                5.0
                + math.sqrt(
                    max(
                        marker.count,
                        1,
                    )
                )
                * 2.0,
            )

            selected = (
                marker.region
                == self.selected_region
            )

            outer = QColor(
                "#DC143C"
                if selected
                else "#720018"
            )
            outer.setAlpha(110)

            painter.setPen(
                Qt.PenStyle.NoPen
            )
            painter.setBrush(outer)
            painter.drawEllipse(
                position,
                radius * 1.7,
                radius * 1.7,
            )

            painter.setBrush(
                QColor(
                    "#FF365F"
                    if selected
                    else "#DC143C"
                )
            )
            painter.drawEllipse(
                position,
                radius,
                radius,
            )

            if selected:
                painter.setPen(
                    QPen(
                        QColor("#F1D7AD"),
                        1,
                    )
                )

                painter.drawText(
                    QRectF(
                        position.x()
                        + radius
                        + 4,
                        position.y()
                        - 12,
                        180,
                        24,
                    ),
                    Qt.AlignmentFlag.AlignLeft
                    | Qt.AlignmentFlag.AlignVCenter,
                    f"{marker.region} "
                    f"[{marker.count}]",
                )

    def draw_overlay(self, painter):
        painter.setPen(
            QColor("#9A7E86")
        )

        painter.drawText(
            QRectF(
                14,
                self.height() - 30,
                self.width() - 28,
                20,
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            "Drag to pan  |  "
            "Wheel to zoom  |  "
            "Double-click to reset  |  "
            "Click marker for reports",
        )

        painter.setPen(
            QColor("#D7B282")
        )

        painter.drawText(
            QRectF(
                14,
                10,
                300,
                24,
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            f"Zoom {self.zoom:.2f}x  |  "
            f"{len(self.markers)} "
            f"mapped regions",
        )

    def project(
        self,
        longitude,
        latitude,
    ):
        base_width = max(
            self.width() - 40,
            1,
        )
        base_height = max(
            self.height() - 60,
            1,
        )

        draw_width = min(
            base_width,
            base_height * 2.0,
        )
        draw_height = (
            draw_width / 2.0
        )

        if draw_height > base_height:
            draw_height = base_height
            draw_width = (
                draw_height * 2.0
            )

        x = (
            longitude + 180.0
        ) / 360.0 * draw_width

        latitude = max(
            -85.0,
            min(85.0, latitude),
        )

        y = (
            85.0 - latitude
        ) / 170.0 * draw_height

        center_x = (
            self.width() / 2.0
        )
        center_y = (
            self.height() / 2.0
        )

        x = (
            x - draw_width / 2.0
        ) * self.zoom

        y = (
            y - draw_height / 2.0
        ) * self.zoom

        return QPointF(
            center_x
            + x
            + self.pan.x(),
            center_y
            + y
            + self.pan.y(),
        )

    def marker_at_position(
        self,
        position,
    ):
        nearest = None
        nearest_distance = 24.0

        for marker in self.markers:
            marker_position = (
                self.project(
                    marker.longitude,
                    marker.latitude,
                )
            )

            distance = math.hypot(
                position.x()
                - marker_position.x(),
                position.y()
                - marker_position.y(),
            )

            if distance < nearest_distance:
                nearest = marker
                nearest_distance = distance

        return nearest

    def mousePressEvent(self, event):
        if (
            event.button()
            == Qt.MouseButton.LeftButton
        ):
            marker = (
                self.marker_at_position(
                    event.position()
                )
            )

            if marker is not None:
                self.selected_region = (
                    marker.region
                )

                self.marker_selected.emit(
                    marker
                )

                self.update()
                event.accept()
                return

            self.drag_origin = (
                event.position()
                - self.pan
            )

            self.setCursor(
                Qt.CursorShape.ClosedHandCursor
            )

            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (
            self.drag_origin is not None
            and event.buttons()
            & Qt.MouseButton.LeftButton
        ):
            self.pan = (
                event.position()
                - self.drag_origin
            )

            self.update()
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if (
            event.button()
            == Qt.MouseButton.LeftButton
        ):
            self.drag_origin = None

            self.setCursor(
                Qt.CursorShape.OpenHandCursor
            )

            event.accept()
            return

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(
        self,
        event,
    ):
        if (
            event.button()
            == Qt.MouseButton.LeftButton
        ):
            self.reset_view()
            event.accept()
            return

        super().mouseDoubleClickEvent(
            event
        )

    def wheelEvent(self, event):
        delta = event.angleDelta().y()

        if delta == 0:
            event.ignore()
            return

        old_zoom = self.zoom

        factor = (
            1.15
            if delta > 0
            else 1.0 / 1.15
        )

        self.zoom = max(
            0.65,
            min(
                8.0,
                self.zoom * factor,
            ),
        )

        cursor = event.position()

        center = QPointF(
            self.width() / 2.0,
            self.height() / 2.0,
        )

        if old_zoom > 0:
            ratio = (
                self.zoom / old_zoom
            )

            self.pan = (
                cursor
                - center
                - (
                    cursor
                    - center
                    - self.pan
                )
                * ratio
            )

        self.update()
        event.accept()
