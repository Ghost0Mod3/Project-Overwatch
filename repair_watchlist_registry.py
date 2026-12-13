from pathlib import Path
import re


path = Path("app/services/watchlist_registry.py")
code = path.read_text(encoding="utf-8-sig")

replacement = '''def remove_watchlist(
    watchlist_id: str,
    path: Path = DEFAULT_WATCHLIST_PATH,
) -> list[Watchlist]:
    normalized_id = Watchlist.normalize_id(
        watchlist_id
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
'''

pattern = r"(?s)def\(.*\Z"

if not re.search(pattern, code):
    raise RuntimeError(
        "remove_watchlist() was not found."
    )

code = re.sub(
    pattern,
    replacement,
    code,
    count=1,
)

path.write_text(code, encoding="utf-8")

print("remove_watchlist() repaired successfully.")
