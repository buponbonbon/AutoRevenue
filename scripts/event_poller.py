"""Zero-Token Event-Driven Poller backed by SQLite (0 LLM calls when no events)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_events (
            event_key TEXT PRIMARY KEY,
            platform TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            poll_runs INTEGER NOT NULL DEFAULT 0,
            events_detected INTEGER NOT NULL DEFAULT 0,
            ai_calls_triggered INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute("INSERT OR IGNORE INTO metrics (id, poll_runs, events_detected, ai_calls_triggered) VALUES (1, 0, 0, 0)")
    conn.commit()
    return conn


def process_events(db_path: Path, candidates: list[dict[str, str]]) -> dict[str, object]:
    """Deterministically filter & deduplicate candidate events without calling any LLM."""
    conn = init_db(db_path)
    now = datetime.now(timezone.utc).isoformat()
    new_events: list[dict[str, str]] = []

    for item in candidates:
        key = f"{item['platform']}:{item['id']}"
        cur = conn.execute("SELECT 1 FROM seen_events WHERE event_key = ?", (key,))
        if cur.fetchone() is not None:
            continue
        conn.execute(
            "INSERT INTO seen_events (event_key, platform, title, status, created_at) VALUES (?, ?, ?, ?, ?)",
            (key, item["platform"], item["title"], "queued_for_ai", now),
        )
        new_events.append(item)

    conn.execute(
        "UPDATE metrics SET poll_runs = poll_runs + 1, events_detected = events_detected + ?",
        (len(new_events),),
    )
    conn.commit()
    conn.close()
    return {
        "status": "NEW_EVENTS" if new_events else "NO_EVENTS",
        "new_count": len(new_events),
        "new_events": new_events,
    }


if __name__ == "__main__":
    res = process_events(Path("data/state.db"), [])
    print(res["status"], "new_count=", res["new_count"])
