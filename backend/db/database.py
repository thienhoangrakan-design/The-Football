"""SQLite connection, save-file management, and automatic backward-compatible schema migration."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from backend.constants import DEFAULT_DELEGATION
from backend.db.schema import SCHEMA_SQL

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAVES_DIR = PROJECT_ROOT / "saves"
DATA_DIR = PROJECT_ROOT / "data"

# Idempotent column migrations so older save files upgrade cleanly without HTTP 500!
MIGRATION_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "clubs": [
        ("city", "TEXT NOT NULL DEFAULT 'London'"),
        ("founded_year", "INTEGER NOT NULL DEFAULT 1885"),
        ("manager_name", "TEXT NOT NULL DEFAULT 'Club Secretary'"),
        ("honors_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("history_text", "TEXT NOT NULL DEFAULT ''"),
    ],
    "players": [
        ("alt_first_name", "TEXT NOT NULL DEFAULT ''"),
        ("alt_last_name", "TEXT NOT NULL DEFAULT ''"),
        ("parent_club_id", "INTEGER"),
        ("loan_expiry", "TEXT NOT NULL DEFAULT ''"),
        ("loan_fee", "INTEGER NOT NULL DEFAULT 0"),
        ("loan_wage_pct", "INTEGER NOT NULL DEFAULT 100"),
        ("loan_option_to_buy", "INTEGER NOT NULL DEFAULT 0"),
        ("loan_listed", "INTEGER NOT NULL DEFAULT 0"),
        ("retained_status", "TEXT NOT NULL DEFAULT 'contracted'"),
        ("on_strike", "INTEGER NOT NULL DEFAULT 0"),
        ("transfer_listed", "INTEGER NOT NULL DEFAULT 0"),
        ("asking_price", "INTEGER NOT NULL DEFAULT 0"),
        ("form_score", "INTEGER NOT NULL DEFAULT 68"),
        ("recent_ratings_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("tactical_familiarity", "INTEGER NOT NULL DEFAULT 74"),
        ("team_chemistry", "INTEGER NOT NULL DEFAULT 76"),
        ("injury_total_days", "INTEGER NOT NULL DEFAULT 0"),
        ("injury_severity", "TEXT NOT NULL DEFAULT ''"),
        ("rehab_phase", "TEXT NOT NULL DEFAULT 'fit'"),
        ("contract_perks_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("goal_bonus", "INTEGER NOT NULL DEFAULT 0"),
        ("appearance_bonus", "INTEGER NOT NULL DEFAULT 0"),
        ("press_report", "TEXT NOT NULL DEFAULT ''"),
        ("unique_skills_json", "TEXT NOT NULL DEFAULT '[]'"),
    ],
    "fixtures": [
        ("weather", "TEXT NOT NULL DEFAULT 'Dry & Firm Turf'"),
    ],
    "negotiations": [
        ("contract_years", "INTEGER NOT NULL DEFAULT 3"),
        ("signing_bonus", "INTEGER NOT NULL DEFAULT 0"),
        ("goal_bonus", "INTEGER NOT NULL DEFAULT 0"),
        ("appearance_bonus", "INTEGER NOT NULL DEFAULT 0"),
        ("perks_json", "TEXT NOT NULL DEFAULT '[]'"),
    ],
}


def ensure_dirs() -> None:
    SAVES_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "packs").mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "templates").mkdir(parents=True, exist_ok=True)


class Database:
    """Thin, fast SQLite wrapper holding one active save-game connection."""

    def __init__(self, db_path: str | Path, auto_migrate: bool = True):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        existed = self.db_path.exists() and self.db_path.stat().st_size > 0
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.execute("PRAGMA journal_mode = WAL;")
        self.conn.execute("PRAGMA synchronous = NORMAL;")
        if existed and auto_migrate:
            self.migrate_schema()

    def init_schema(self) -> None:
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def migrate_schema(self) -> None:
        """Safely upgrade any older save database to the latest schema without data loss."""
        existing_tables = {
            r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if not existing_tables:
            return
        # Ensure all new tables exist (CREATE TABLE IF NOT EXISTS is safe)
        self.conn.executescript(SCHEMA_SQL)

        for table, cols in MIGRATION_COLUMNS.items():
            if table not in existing_tables:
                continue
            present = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()}
            for col_name, col_def in cols:
                if col_name not in present:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")

        # Ensure essential game_meta defaults exist
        meta_defaults = {
            "name_mode": "historical",
            "language": "en",
            "union_tension": "48",
            "wage_cap_active": "1",
            "delegation_json": json.dumps(DEFAULT_DELEGATION),
            "manager_context_json": json.dumps({
                "trophies_won": 0, "win_streak": 0, "unbeaten_streak": 0, "loss_streak": 0,
                "last_10": [], "last_formation": "", "same_formation_unbeaten": 0, "total_matches": 0, "total_wins": 0,
            }),
        }
        for k, v in meta_defaults.items():
            self.conn.execute("INSERT OR IGNORE INTO game_meta (key, value) VALUES (?, ?)", (k, v))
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
            tmp = Database(p, auto_migrate=False)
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
                "current_date": meta.get("current_date", "1908-07-15"),
                "season_year": int(meta.get("season_year", "1908")),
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
