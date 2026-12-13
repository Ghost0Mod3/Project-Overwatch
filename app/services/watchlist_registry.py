from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from app.core.watchlist import Watchlist


DEFAULT_WATCHLIST_PATH = Path("config/watchlists.json")


class WatchlistRegistryError(RuntimeError):
    pass


def load_watchlists(path=DEFAULT_WATCHLIST_PATH):
    path = Path(path)

    if not path.exists():
        return []

    try:
        with path.open(
            "r",
            encoding="utf-8-sig",
        ) as file:
            raw_watchlists = json.load(file)

    except json.JSONDecodeError as error:
        raise WatchlistRegistryError(
            f"Invalid watchlist JSON: {error}"
        ) from error

    except OSError as error:
        raise WatchlistRegistryError(
            f"Unable to read watchlists: {error}"
        ) from error

    if not isinstance(raw_watchlists, list):
        raise WatchlistRegistryError(
            "Watchlist configuration must contain a JSON list."
        )

    watchlists = []
    watchlist_ids = set()

    for index, raw_watchlist in enumerate(
        raw_watchlists,
        start=1,
    ):
        if not isinstance(raw_watchlist, dict):
            raise WatchlistRegistryError(
                f"Watchlist entry {index} must be a JSON object."
            )

        try:
            watchlist = Watchlist(**raw_watchlist)

        except (TypeError, ValueError) as error:
            raise WatchlistRegistryError(
                f"Invalid watchlist entry {index}: {error}"
            ) from error

        if watchlist.id in watchlist_ids:
            raise WatchlistRegistryError(
                f"Duplicate watchlist ID: {watchlist.id}"
            )

        watchlist_ids.add(watchlist.id)
        watchlists.append(watchlist)

    return watchlists


def save_watchlists(
    watchlists,
    path=DEFAULT_WATCHLIST_PATH,
):
    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    watchlist_ids = set()
    serialized_watchlists = []

    for index, watchlist in enumerate(
        watchlists,
        start=1,
    ):
        if not isinstance(watchlist, Watchlist):
            raise WatchlistRegistryError(
                f"Watchlist {index} is not a Watchlist object."
            )

        watchlist.validate()

        if watchlist.id in watchlist_ids:
            raise WatchlistRegistryError(
                f"Duplicate watchlist ID: {watchlist.id}"
            )

        watchlist_ids.add(watchlist.id)
        serialized_watchlists.append(
            watchlist.to_dictionary()
        )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            delete=False,
            dir=path.parent,
            prefix=path.name + ".",
            suffix=".tmp",
        ) as temporary_file:
            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                serialized_watchlists,
                temporary_file,
                indent=2,
                ensure_ascii=False,
            )

            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        temporary_path.replace(path)

    except OSError as error:
        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink(
                missing_ok=True
            )

        raise WatchlistRegistryError(
            f"Unable to save watchlists: {error}"
        ) from error


def get_enabled_watchlists(
    path=DEFAULT_WATCHLIST_PATH,
):
    return [
        watchlist
        for watchlist in load_watchlists(path)
        if watchlist.enabled
    ]


def add_watchlist(
    watchlist,
    path=DEFAULT_WATCHLIST_PATH,
):
    if not isinstance(watchlist, Watchlist):
        raise WatchlistRegistryError(
            "The supplied value is not a Watchlist object."
        )

    watchlists = load_watchlists(path)

    if any(
        existing.id == watchlist.id
        for existing in watchlists
    ):
        raise WatchlistRegistryError(
            f"Watchlist already exists: {watchlist.id}"
        )

    watchlists.append(watchlist)
    save_watchlists(watchlists, path)

    return watchlists


def update_watchlist(
    watchlist,
    path=DEFAULT_WATCHLIST_PATH,
):
    if not isinstance(watchlist, Watchlist):
        raise WatchlistRegistryError(
            "The supplied value is not a Watchlist object."
        )

    watchlists = load_watchlists(path)

    updated_watchlists = []
    found = False

    for existing in watchlists:
        if existing.id == watchlist.id:
            updated_watchlists.append(watchlist)
            found = True
        else:
            updated_watchlists.append(existing)

    if not found:
        raise WatchlistRegistryError(
            f"Unknown watchlist ID: {watchlist.id}"
        )

    save_watchlists(
        updated_watchlists,
        path,
    )

    return updated_watchlists


def remove_watchlist(
    watchlist_id,
    path=DEFAULT_WATCHLIST_PATH,
):
    normalized_id = Watchlist.normalize_id(
        watchlist_id
    )

    if not normalized_id:
        raise WatchlistRegistryError(
            "Watchlist ID cannot be empty."
        )

    watchlists = load_watchlists(path)

    updated_watchlists = [
        watchlist
        for watchlist in watchlists
        if watchlist.id != normalized_id
    ]

    if len(updated_watchlists) == len(watchlists):
        raise WatchlistRegistryError(
            f"Unknown watchlist ID: {normalized_id}"
        )

    save_watchlists(
        updated_watchlists,
        path,
    )

    return updated_watchlists
