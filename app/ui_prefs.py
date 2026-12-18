"""
Durable UI/client preferences.

The renderer's origin is http://127.0.0.1:<random-port>, and the backend binds a fresh port
every launch — so localStorage (per-origin) is blank on every launch and the UI language, theme,
"Got it" card and voice ack reset each time. In a local-first product a preference is the user's
data, not a browser crumb: these live here, in the same encrypted SQLite DB as everything else.

An OPEN key→value store (not a fixed whitelist) so adding a preference later is just a new key —
the structural answer to "every preference anyone adds from now on", not only the four the audit
caught. Keys/values are bounded so the open store can't be abused.
"""
import re
from contextlib import closing

from db import get_db

_KEY_RE = re.compile(r"^[a-z0-9_]{1,40}$")      # snake_case, bounded
_MAX_VALUE = 2048                               # a preference, not a payload


def _validate(key: str, value: str) -> None:
    if not isinstance(key, str) or not _KEY_RE.match(key):
        raise ValueError(f"invalid pref key: {key!r} (expected ^[a-z0-9_]{{1,40}}$)")
    if not isinstance(value, str) or len(value) > _MAX_VALUE:
        raise ValueError(f"invalid pref value for {key!r} (expected str ≤ {_MAX_VALUE} chars)")


def get_prefs() -> dict[str, str]:
    """All stored UI prefs as a flat {key: value} map (empty on a fresh install)."""
    with closing(get_db()) as db:
        rows = db.execute("SELECT key, value FROM ui_prefs").fetchall()
    return {r[0]: r[1] for r in rows}


def get_pref(key: str, default: str | None = None) -> str | None:
    with closing(get_db()) as db:
        row = db.execute("SELECT value FROM ui_prefs WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def set_prefs(updates: dict[str, str]) -> None:
    """Upsert one or more prefs. Validates every key/value BEFORE writing any (all-or-nothing)."""
    for k, v in updates.items():
        _validate(k, v)
    with closing(get_db()) as db:
        for k, v in updates.items():
            db.execute(
                "INSERT INTO ui_prefs(key, value) VALUES(?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (k, v),
            )
        db.commit()
