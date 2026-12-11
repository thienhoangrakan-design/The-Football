"""SQLite connection and save-file management for The Football."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from backend.db.schema import SCHEMA_SQL

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAVES_DIR = PROJECT_ROOT / "saves"
DATA_DIR = PROJECT_ROOT / "data"


def ensure_dirs() -> None:
    SAVES_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "packs").mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "templates").mkdir(parents=True, exist_ok=True)


class Database:
    """Thin, fast SQLite wrapper holding one active save-game connection."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.execute("PRAGMA journal_mode = WAL;")
        self.conn.execute("PRAGMA synchronous = NORMAL;")

    def init_schema(self) -> None:
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def query_all(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> list[dict[str, Any]]:
        cur = self.conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]

    def query_one(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> dict[str, Any] | None:
        cur = self.conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = (), commit: bool = True) -> int:
        cur = self.conn.execute(sql, params)
        if commit:
            self.conn.commit()
        return cur.lastrowid or 0

    def executemany(self, sql: str, rows: list[tuple[Any, ...]], commit: bool = True) -> None:
        self.conn.executemany(sql, rows)
        if commit:
            self.conn.commit()

    def get_meta(self, key: str, default: str | None = None) -> str | None:
        row = self.query_one("SELECT value FROM game_meta WHERE key = ?", (key,))
        return row["value"] if row else default

    def set_meta(self, key: str, value: Any, commit: bool = True) -> None:
        self.execute(
            "INSERT OR REPLACE INTO game_meta (key, value) VALUES (?, ?)",
            (key, str(value)),
            commit=commit,
        )

    def get_all_meta(self) -> dict[str, str]:
        rows = self.query_all("SELECT key, value FROM game_meta")
        return {r["key"]: r["value"] for r in rows}

    def add_inbox(
        self,
        msg_date: str,
        sender: str,
        subject: str,
        body: str,
        category: str = "news",
        related_id: int | None = None,
        commit: bool = True,
    ) -> int:
        return self.execute(
            """
            INSERT INTO inbox_messages (msg_date, sender, subject, body, category, is_read, related_id)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (msg_date, sender, subject, body, category, related_id),
            commit=commit,
        )


def list_saves() -> list[dict[str, Any]]:
    ensure_dirs()
    saves: list[dict[str, Any]] = []
    for p in sorted(SAVES_DIR.glob("*.db"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            tmp = Database(p)
            meta = tmp.get_all_meta()
            club = None
            if meta.get("user_club_id"):
                club = tmp.query_one("SELECT name FROM clubs WHERE id = ?", (int(meta["user_club_id"]),))
            tmp.close()
            saves.append({
                "filename": p.name,
                "save_name": meta.get("save_name", p.stem),
                "manager_name": meta.get("manager_name", "Manager"),
                "club_name": club["name"] if club else "Unemployed",
                "current_date": meta.get("current_date", "2026-07-01"),
                "season_year": int(meta.get("season_year", "2026")),
                "anime_pack_enabled": meta.get("anime_pack_enabled", "0") == "1",
                "size_kb": round(p.stat().st_size / 1024, 1),
            })
        except Exception:
            continue
    return saves


def sanitize_save_filename(save_name: str) -> str:
    safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in save_name.strip())
    safe = safe.strip("_") or "the_football_save"
    return f"{safe}.db"
