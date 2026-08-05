from __future__ import annotations

import sqlite3
import time
from pathlib import Path


class AndonStore:
    def __init__(self, path: str | Path = "andonlite.sqlite", *, ideal_cycle_s: float = 5.0) -> None:
        if ideal_cycle_s <= 0:
            raise ValueError("ideal cycle must be positive")
        self.ideal_cycle_s = ideal_cycle_s
        self.connection = sqlite3.connect(str(path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                kind TEXT NOT NULL,
                occurred_at REAL NOT NULL,
                reason TEXT,
                call_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS calls (
                id INTEGER PRIMARY KEY,
                reason TEXT NOT NULL,
                called_at REAL NOT NULL,
                acknowledged_at REAL,
                resolved_at REAL,
                status TEXT NOT NULL
            );
            """
        )

    def _event(self, kind: str, at: float | None = None, reason: str | None = None, call_id: int | None = None) -> int:
        at = time.time() if at is None else at
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO events(kind, occurred_at, reason, call_id) VALUES (?, ?, ?, ?)",
                (kind, at, reason, call_id),
            )
        return int(cursor.lastrowid)

    def start(self, at: float | None = None) -> None:
        if self.running():
            raise ValueError("run is already active")
        self._event("start", at)

    def stop(self, at: float | None = None) -> None:
        if not self.running():
            raise ValueError("run is not active")
        self._event("stop", at)

    def count(self, quality: str = "good", at: float | None = None) -> None:
        if quality not in {"good", "reject"}:
            raise ValueError("quality must be good or reject")
        self._event(quality, at)

    def call(self, reason: str, at: float | None = None) -> int:
        reason = reason.strip()
        if not reason:
            raise ValueError("andon reason is required")
        at = time.time() if at is None else at
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO calls(reason, called_at, status) VALUES (?, ?, 'open')", (reason, at)
            )
            call_id = int(cursor.lastrowid)
            self.connection.execute(
                "INSERT INTO events(kind, occurred_at, reason, call_id) VALUES ('call', ?, ?, ?)",
                (at, reason, call_id),
            )
        return call_id

    def acknowledge(self, call_id: int, at: float | None = None) -> None:
        at = time.time() if at is None else at
        with self.connection:
            cursor = self.connection.execute(
                "UPDATE calls SET acknowledged_at = ?, status = 'acknowledged' WHERE id = ? AND status = 'open'",
                (at, call_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("call is not open")
            self.connection.execute(
                "INSERT INTO events(kind, occurred_at, call_id) VALUES ('acknowledge', ?, ?)", (at, call_id)
            )

    def resolve(self, call_id: int, at: float | None = None) -> None:
        at = time.time() if at is None else at
        with self.connection:
            cursor = self.connection.execute(
                "UPDATE calls SET resolved_at = ?, status = 'resolved' WHERE id = ? AND status IN ('open', 'acknowledged')",
                (at, call_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("call is already resolved or does not exist")
            self.connection.execute(
                "INSERT INTO events(kind, occurred_at, call_id) VALUES ('resolve', ?, ?)", (at, call_id)
            )

    def running(self) -> bool:
        row = self.connection.execute(
            "SELECT kind FROM events WHERE kind IN ('start', 'stop') ORDER BY occurred_at DESC, id DESC LIMIT 1"
        ).fetchone()
        return bool(row and row["kind"] == "start")

    def _runtime(self, now: float) -> tuple[float, float]:
        rows = self.connection.execute(
            "SELECT kind, occurred_at FROM events WHERE kind IN ('start', 'stop') ORDER BY occurred_at, id"
        ).fetchall()
        if not rows:
            return 0.0, 0.0
        first = rows[0]["occurred_at"]
        runtime = 0.0
        active_since: float | None = None
        for row in rows:
            if row["kind"] == "start" and active_since is None:
                active_since = row["occurred_at"]
            elif row["kind"] == "stop" and active_since is not None:
                runtime += max(0.0, row["occurred_at"] - active_since)
                active_since = None
        if active_since is not None:
            runtime += max(0.0, now - active_since)
        return runtime, max(0.0, now - first)

    def snapshot(self, now: float | None = None) -> dict[str, object]:
        now = time.time() if now is None else now
        runtime, scheduled = self._runtime(now)
        counts = dict(
            self.connection.execute(
                "SELECT SUM(kind = 'good') AS good, SUM(kind = 'reject') AS reject FROM events"
            ).fetchone()
        )
        good, reject = int(counts["good"] or 0), int(counts["reject"] or 0)
        total = good + reject
        availability = runtime / scheduled if scheduled else 0.0
        performance = min(1.0, self.ideal_cycle_s * total / runtime) if runtime else 0.0
        quality = good / total if total else 0.0
        calls = [dict(row) for row in self.connection.execute("SELECT * FROM calls ORDER BY called_at DESC LIMIT 50")]
        response_times = [row["acknowledged_at"] - row["called_at"] for row in calls if row["acknowledged_at"] is not None]
        return {
            "running": self.running(),
            "good_count": good,
            "reject_count": reject,
            "availability": availability,
            "performance": performance,
            "quality": quality,
            "oee": availability * performance * quality,
            "runtime_s": runtime,
            "average_response_s": sum(response_times) / len(response_times) if response_times else None,
            "calls": calls,
        }

