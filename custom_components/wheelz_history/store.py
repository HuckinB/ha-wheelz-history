"""SQLite store for Wheelz drives. Standard library only; callers run it in an executor."""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

from .models import Drive

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS drives (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    start_ts REAL NOT NULL,
    end_ts REAL NOT NULL,
    start_lat REAL NOT NULL,
    start_lon REAL NOT NULL,
    end_lat REAL NOT NULL,
    end_lon REAL NOT NULL,
    distance_mi REAL NOT NULL,
    max_speed_mph REAL,
    avg_speed_mph REAL,
    duration_s REAL NOT NULL,
    vehicle_id TEXT,
    vehicle_make TEXT,
    vehicle_model TEXT,
    vehicle_year INTEGER,
    drive_role TEXT,
    drive_category TEXT,
    track_point_count INTEGER DEFAULT 0,
    peak_lateral_g REAL,
    peak_accel_g REAL,
    peak_braking_g REAL,
    peak_combined_g REAL,
    turns_left INTEGER DEFAULT 0,
    turns_right INTEGER DEFAULT 0,
    hard_braking_count INTEGER DEFAULT 0,
    hard_accel_count INTEGER DEFAULT 0,
    stop_count INTEGER DEFAULT 0,
    idle_seconds INTEGER DEFAULT 0,
    elevation_gain_m REAL,
    elevation_loss_m REAL,
    speed_bucket_shares TEXT,
    can_see_speed INTEGER DEFAULT 1,
    source TEXT NOT NULL DEFAULT 'own'
);
CREATE INDEX IF NOT EXISTS drives_username_ts ON drives (username, start_ts);
CREATE INDEX IF NOT EXISTS drives_start_ts ON drives (start_ts);
CREATE TABLE IF NOT EXISTS friends (
    username TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    total_miles REAL,
    total_hours REAL,
    total_drives INTEGER,
    last_lat REAL,
    last_lon REAL,
    last_seen_ts REAL,
    is_driving INTEGER DEFAULT 0,
    last_heading REAL,
    last_speed_mph REAL,
    last_route_json TEXT
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

DRIVE_COLUMNS = (
    "id", "username", "start_ts", "end_ts", "start_lat", "start_lon", "end_lat", "end_lon",
    "distance_mi", "max_speed_mph", "avg_speed_mph", "duration_s", "vehicle_id",
    "vehicle_make", "vehicle_model", "vehicle_year", "drive_role", "drive_category",
    "track_point_count", "peak_lateral_g", "peak_accel_g", "peak_braking_g",
    "peak_combined_g", "turns_left", "turns_right", "hard_braking_count",
    "hard_accel_count", "stop_count", "idle_seconds", "elevation_gain_m",
    "elevation_loss_m", "speed_bucket_shares", "can_see_speed", "source",
)


def _drive_row(d: Drive) -> tuple:
    import json

    return (
        d.id, d.username, d.start_ts, d.end_ts, d.start_lat, d.start_lon, d.end_lat, d.end_lon,
        d.distance_mi, d.max_speed_mph, d.avg_speed_mph, d.duration_s, d.vehicle_id,
        d.vehicle_make, d.vehicle_model, d.vehicle_year, d.drive_role, d.drive_category,
        d.track_point_count, d.peak_lateral_g, d.peak_accel_g, d.peak_braking_g,
        d.peak_combined_g, d.turns_left, d.turns_right, d.hard_braking_count,
        d.hard_accel_count, d.stop_count, d.idle_seconds, d.elevation_gain_m,
        d.elevation_loss_m, json.dumps(d.speed_bucket_shares), int(d.can_see_speed), d.source,
    )


class WheelzStore:
    """Thread-safe wrapper around one SQLite file."""

    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        self._lock = threading.RLock()
        self._db: sqlite3.Connection | None = None

    def open(self) -> None:
        with self._lock:
            if self._db is not None:
                return
            if self._path != ":memory:":
                Path(self._path).parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self._path, check_same_thread=False)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.executescript(SCHEMA)
            self._migrate(db)
            db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            db.commit()
            self._db = db

    @staticmethod
    def _migrate(db: sqlite3.Connection) -> None:
        """Add columns introduced after a friends table already existed on disk.
        CREATE TABLE IF NOT EXISTS leaves an existing table's columns untouched."""
        existing = {row["name"] for row in db.execute("PRAGMA table_info(friends)")}
        for column, ddl_type in (
            ("last_heading", "REAL"), ("last_speed_mph", "REAL"), ("last_route_json", "TEXT"),
        ):
            if column not in existing:
                db.execute(f"ALTER TABLE friends ADD COLUMN {column} {ddl_type}")

    def close(self) -> None:
        with self._lock:
            if self._db is not None:
                self._db.commit()
                self._db.close()
                self._db = None

    @property
    def db(self) -> sqlite3.Connection:
        if self._db is None:
            raise RuntimeError("store is not open")
        return self._db

    def add_drives(self, drives: Iterable[Drive]) -> int:
        rows = [_drive_row(d) for d in drives]
        if not rows:
            return 0
        placeholders = ",".join("?" * len(DRIVE_COLUMNS))
        with self._lock:
            before = self.db.total_changes
            self.db.executemany(
                f"INSERT OR IGNORE INTO drives ({','.join(DRIVE_COLUMNS)}) "
                f"VALUES ({placeholders})",
                rows,
            )
            added = self.db.total_changes - before
            self.db.commit()
            return added

    def upsert_friend(
        self,
        username: str,
        display_name: str,
        *,
        total_miles: float | None = None,
        total_hours: float | None = None,
        total_drives: int | None = None,
        last_lat: float | None = None,
        last_lon: float | None = None,
        last_seen_ts: float | None = None,
        is_driving: bool = False,
    ) -> None:
        with self._lock:
            self.db.execute(
                "INSERT INTO friends (username, display_name, total_miles, total_hours, "
                "total_drives, last_lat, last_lon, last_seen_ts, is_driving) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(username) DO UPDATE SET "
                "display_name=excluded.display_name, "
                "total_miles=COALESCE(excluded.total_miles, friends.total_miles), "
                "total_hours=COALESCE(excluded.total_hours, friends.total_hours), "
                "total_drives=COALESCE(excluded.total_drives, friends.total_drives), "
                "last_lat=COALESCE(excluded.last_lat, friends.last_lat), "
                "last_lon=COALESCE(excluded.last_lon, friends.last_lon), "
                "last_seen_ts=COALESCE(excluded.last_seen_ts, friends.last_seen_ts), "
                "is_driving=excluded.is_driving",
                (
                    username, display_name, total_miles, total_hours, total_drives,
                    last_lat, last_lon, last_seen_ts, int(is_driving),
                ),
            )
            self.db.commit()

    def purge(self, older_than_ts: float) -> int:
        with self._lock:
            before = self.db.total_changes
            self.db.execute("DELETE FROM drives WHERE start_ts < ?", (older_than_ts,))
            removed = self.db.total_changes - before
            self.db.commit()
            return removed

    def set_meta(self, key: str, value: str) -> None:
        with self._lock:
            self.db.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value)
            )
            self.db.commit()

    def get_meta(self, key: str) -> str | None:
        with self._lock:
            row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else None

    def friends(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self.db.execute(
                "SELECT * FROM friends ORDER BY display_name COLLATE NOCASE"
            )]

    def driving_usernames(self) -> list[str]:
        """Friends the last overview/live poll marked as currently driving."""
        with self._lock:
            return [
                r["username"] for r in self.db.execute(
                    "SELECT username FROM friends WHERE is_driving = 1"
                )
            ]

    # Hard cap on stored live-route points, regardless of what the API hands back,
    # so a long drive never grows the row without bound.
    MAX_ROUTE_POINTS = 600

    def update_live(
        self,
        username: str,
        *,
        is_driving: bool,
        lat: float | None = None,
        lon: float | None = None,
        heading: float | None = None,
        speed_mph: float | None = None,
        last_seen_ts: float | None = None,
        route_points: list[tuple[float, float]] | None = None,
    ) -> None:
        """Fast-path update from watchLiveDrive - only touches a known friend row,
        never inserts (the friend only exists once getFriendsOverview has seen them)."""
        import json

        route_json = None
        if route_points is not None:
            route_json = json.dumps(route_points[-self.MAX_ROUTE_POINTS:])
        with self._lock:
            self.db.execute(
                "UPDATE friends SET is_driving=?, "
                "last_lat=COALESCE(?, last_lat), last_lon=COALESCE(?, last_lon), "
                "last_heading=COALESCE(?, last_heading), last_speed_mph=COALESCE(?, last_speed_mph), "
                "last_seen_ts=COALESCE(?, last_seen_ts), "
                "last_route_json=COALESCE(?, last_route_json) "
                "WHERE username=?",
                (int(is_driving), lat, lon, heading, speed_mph, last_seen_ts, route_json, username),
            )
            self.db.commit()

    def drives(
        self,
        usernames: list[str] | None,
        start: float,
        end: float,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM drives WHERE start_ts < ? AND end_ts >= ?"
        args: list[Any] = [end, start]
        if usernames is not None:
            if not usernames:
                return []
            sql += f" AND username IN ({','.join('?' * len(usernames))})"
            args += usernames
        sql += " ORDER BY start_ts"
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        with self._lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def count(self) -> int:
        with self._lock:
            return self.db.execute("SELECT COUNT(*) FROM drives").fetchone()[0]

    def bounds(self) -> tuple[float, float] | None:
        with self._lock:
            row = self.db.execute("SELECT MIN(start_ts), MAX(end_ts) FROM drives").fetchone()
            return (row[0], row[1]) if row and row[0] is not None else None
