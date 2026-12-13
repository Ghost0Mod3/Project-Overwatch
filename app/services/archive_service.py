from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


APP_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ARCHIVE_PATH = (
    APP_ROOT / "data" / "the_network.db"
)


class ArchiveServiceError(RuntimeError):
    pass


class ClosingConnection(sqlite3.Connection):
    """SQLite connection that closes after a with block."""

    def __exit__(
        self,
        exception_type,
        exception_value,
        traceback,
    ):
        try:
            return super().__exit__(
                exception_type,
                exception_value,
                traceback,
            )
        finally:
            self.close()


@dataclass(slots=True)
class ArchiveRecord:
    id: int
    title: str
    url: str
    source: str
    summary: str
    region: str
    category: str
    published_at: str
    archived_at: str
    bookmarked: bool
    notes: str


class ArchiveService:
    def __init__(
        self,
        database_path=DEFAULT_ARCHIVE_PATH,
    ):
        self.database_path = Path(
            database_path
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize_database()

    def connect(self):
        connection = sqlite3.connect(
            self.database_path,
            timeout=10,
            factory=ClosingConnection,
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )
        connection.execute(
            "PRAGMA journal_mode = WAL"
        )

        return connection

    def initialize_database(self):
        schema = """
        CREATE TABLE IF NOT EXISTS archived_articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL DEFAULT '',
            summary TEXT NOT NULL DEFAULT '',
            region TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '',
            published_at TEXT NOT NULL DEFAULT '',
            archived_at TEXT NOT NULL,
            bookmarked INTEGER NOT NULL DEFAULT 0
                CHECK (bookmarked IN (0, 1)),
            notes TEXT NOT NULL DEFAULT ''
        );

        CREATE INDEX IF NOT EXISTS
            idx_archived_articles_source
        ON archived_articles(source);

        CREATE INDEX IF NOT EXISTS
            idx_archived_articles_region
        ON archived_articles(region);

        CREATE INDEX IF NOT EXISTS
            idx_archived_articles_category
        ON archived_articles(category);

        CREATE INDEX IF NOT EXISTS
            idx_archived_articles_archived_at
        ON archived_articles(archived_at);

        CREATE INDEX IF NOT EXISTS
            idx_archived_articles_bookmarked
        ON archived_articles(bookmarked);
        """

        try:
            with self.connect() as connection:
                connection.executescript(schema)

        except sqlite3.Error as error:
            raise ArchiveServiceError(
                "Unable to initialize Archive database: "
                + str(error)
            ) from error

    def archive_article(self, article):
        title = self.clean_text(
            getattr(article, "title", "")
        )
        url = self.clean_text(
            getattr(article, "url", "")
        )

        if not title:
            raise ArchiveServiceError(
                "Archived articles require a title."
            )

        if not url:
            raise ArchiveServiceError(
                "Archived articles require a URL."
            )

        values = {
            "title": title,
            "url": url,
            "source": self.clean_text(
                getattr(article, "source", "")
            ),
            "summary": self.clean_text(
                getattr(article, "summary", "")
            ),
            "region": self.clean_text(
                getattr(article, "region", "")
            ),
            "category": self.clean_text(
                getattr(article, "category", "")
            ),
            "published_at": self.normalize_date(
                getattr(
                    article,
                    "published_at",
                    "",
                )
            ),
            "archived_at": self.utc_now(),
        }

        statement = """
        INSERT INTO archived_articles (
            title,
            url,
            source,
            summary,
            region,
            category,
            published_at,
            archived_at
        )
        VALUES (
            :title,
            :url,
            :source,
            :summary,
            :region,
            :category,
            :published_at,
            :archived_at
        )
        ON CONFLICT(url) DO UPDATE SET
            title = excluded.title,
            source = excluded.source,
            summary = excluded.summary,
            region = excluded.region,
            category = excluded.category,
            published_at = excluded.published_at
        """

        try:
            with self.connect() as connection:
                connection.execute(
                    statement,
                    values,
                )

                row = connection.execute(
                    """
                    SELECT *
                    FROM archived_articles
                    WHERE url = ?
                    """,
                    (url,),
                ).fetchone()

        except sqlite3.Error as error:
            raise ArchiveServiceError(
                "Unable to archive article: "
                + str(error)
            ) from error

        return self.row_to_record(row)

    def archive_articles(self, articles):
        archived_records = []

        try:
            for article in articles:
                archived_records.append(
                    self.archive_article(article)
                )

        except ArchiveServiceError:
            raise

        return archived_records

    def get_record(self, record_id):
        try:
            with self.connect() as connection:
                row = connection.execute(
                    """
                    SELECT *
                    FROM archived_articles
                    WHERE id = ?
                    """,
                    (int(record_id),),
                ).fetchone()

        except (
            sqlite3.Error,
            TypeError,
            ValueError,
        ) as error:
            raise ArchiveServiceError(
                "Unable to retrieve archived article: "
                + str(error)
            ) from error

        if row is None:
            return None

        return self.row_to_record(row)

    def search(
        self,
        query="",
        source="",
        region="",
        category="",
        bookmarked_only=False,
        limit=250,
    ):
        clauses = []
        parameters = []

        query = self.clean_text(query)
        source = self.clean_text(source)
        region = self.clean_text(region)
        category = self.clean_text(category)

        if query:
            pattern = "%" + query + "%"

            clauses.append(
                """
                (
                    title LIKE ?
                    OR summary LIKE ?
                    OR source LIKE ?
                    OR notes LIKE ?
                )
                """
            )

            parameters.extend(
                [
                    pattern,
                    pattern,
                    pattern,
                    pattern,
                ]
            )

        if source:
            clauses.append(
                "source = ? COLLATE NOCASE"
            )
            parameters.append(source)

        if region:
            clauses.append(
                "region = ? COLLATE NOCASE"
            )
            parameters.append(region)

        if category:
            clauses.append(
                "category = ? COLLATE NOCASE"
            )
            parameters.append(category)

        if bookmarked_only:
            clauses.append(
                "bookmarked = 1"
            )

        where_clause = ""

        if clauses:
            where_clause = (
                "WHERE "
                + " AND ".join(clauses)
            )

        safe_limit = max(
            1,
            min(int(limit), 1000),
        )

        statement = (
            """
            SELECT *
            FROM archived_articles
            """
            + where_clause
            + """
            ORDER BY
                bookmarked DESC,
                archived_at DESC,
                id DESC
            LIMIT ?
            """
        )

        parameters.append(safe_limit)

        try:
            with self.connect() as connection:
                rows = connection.execute(
                    statement,
                    parameters,
                ).fetchall()

        except (
            sqlite3.Error,
            TypeError,
            ValueError,
        ) as error:
            raise ArchiveServiceError(
                "Unable to search Archive: "
                + str(error)
            ) from error

        return [
            self.row_to_record(row)
            for row in rows
        ]

    def update_bookmark(
        self,
        record_id,
        bookmarked,
    ):
        try:
            with self.connect() as connection:
                cursor = connection.execute(
                    """
                    UPDATE archived_articles
                    SET bookmarked = ?
                    WHERE id = ?
                    """,
                    (
                        1 if bookmarked else 0,
                        int(record_id),
                    ),
                )

                if cursor.rowcount == 0:
                    raise ArchiveServiceError(
                        "Archived article was not found."
                    )

        except ArchiveServiceError:
            raise

        except (
            sqlite3.Error,
            TypeError,
            ValueError,
        ) as error:
            raise ArchiveServiceError(
                "Unable to update bookmark: "
                + str(error)
            ) from error

        return self.get_record(record_id)

    def update_notes(
        self,
        record_id,
        notes,
    ):
        notes = str(notes or "").strip()

        try:
            with self.connect() as connection:
                cursor = connection.execute(
                    """
                    UPDATE archived_articles
                    SET notes = ?
                    WHERE id = ?
                    """,
                    (
                        notes,
                        int(record_id),
                    ),
                )

                if cursor.rowcount == 0:
                    raise ArchiveServiceError(
                        "Archived article was not found."
                    )

        except ArchiveServiceError:
            raise

        except (
            sqlite3.Error,
            TypeError,
            ValueError,
        ) as error:
            raise ArchiveServiceError(
                "Unable to update notes: "
                + str(error)
            ) from error

        return self.get_record(record_id)

    def delete_record(self, record_id):
        try:
            with self.connect() as connection:
                cursor = connection.execute(
                    """
                    DELETE FROM archived_articles
                    WHERE id = ?
                    """,
                    (int(record_id),),
                )

                return cursor.rowcount > 0

        except (
            sqlite3.Error,
            TypeError,
            ValueError,
        ) as error:
            raise ArchiveServiceError(
                "Unable to delete archived article: "
                + str(error)
            ) from error

    def count(self):
        try:
            with self.connect() as connection:
                row = connection.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM archived_articles
                    """
                ).fetchone()

        except sqlite3.Error as error:
            raise ArchiveServiceError(
                "Unable to count archived articles: "
                + str(error)
            ) from error

        return int(row["total"])

    def distinct_values(self, field_name):
        allowed_fields = {
            "source",
            "region",
            "category",
        }

        if field_name not in allowed_fields:
            raise ArchiveServiceError(
                "Unsupported Archive field: "
                + str(field_name)
            )

        statement = (
            "SELECT DISTINCT "
            + field_name
            + " AS value "
            + "FROM archived_articles "
            + "WHERE "
            + field_name
            + " <> '' "
            + "ORDER BY "
            + field_name
            + " COLLATE NOCASE"
        )

        try:
            with self.connect() as connection:
                rows = connection.execute(
                    statement
                ).fetchall()

        except sqlite3.Error as error:
            raise ArchiveServiceError(
                "Unable to load Archive filters: "
                + str(error)
            ) from error

        return [
            row["value"]
            for row in rows
        ]

    @staticmethod
    def row_to_record(row):
        return ArchiveRecord(
            id=int(row["id"]),
            title=row["title"],
            url=row["url"],
            source=row["source"],
            summary=row["summary"],
            region=row["region"],
            category=row["category"],
            published_at=row["published_at"],
            archived_at=row["archived_at"],
            bookmarked=bool(
                row["bookmarked"]
            ),
            notes=row["notes"],
        )

    @staticmethod
    def clean_text(value):
        return " ".join(
            str(value or "").split()
        ).strip()

    @staticmethod
    def normalize_date(value):
        if value is None:
            return ""

        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(
                    tzinfo=timezone.utc
                )

            return value.astimezone(
                timezone.utc
            ).isoformat()

        return str(value).strip()

    @staticmethod
    def utc_now():
        return datetime.now(
            timezone.utc
        ).isoformat()
