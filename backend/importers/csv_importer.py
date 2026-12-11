"""Import real-world or custom players from CSV into an active The Football SQLite save (1-100 scale)."""
from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Any

from backend.constants import ALL_ATTRS, POSITIONS
from backend.db.database import Database
from backend.generators.world_gen import PLAYER_INSERT_SQL, _build_player_tuple


def _normalize_attr_100(raw: Any) -> int:
    val = float(raw)
    if val <= 20:  # Convert FM 1-20 scale cleanly to 1-100
        val = val * 5.0
    return max(1, min(100, int(round(val))))


def import_players_from_csv(db: Database, csv_path: str | Path, origin_pack: str = "real_import") -> dict[str, Any]:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")

    season_year = int(db.get_meta("season_year", "1908") or "1908")
    nations = {r["code"].upper(): r["id"] for r in db.query_all("SELECT id, code FROM nations")}
    clubs_by_short = {r["short_name"].upper(): r["id"] for r in db.query_all("SELECT id, short_name FROM clubs")}
    clubs_by_name = {r["name"].lower(): r["id"] for r in db.query_all("SELECT id, name FROM clubs")}
    rng = random.Random(42)

    rows_to_insert: list[tuple[Any, ...]] = []
    skipped = 0

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            fn = (row.get("first_name") or "").strip()
            ln = (row.get("last_name") or "").strip()
            if not fn and not ln:
                skipped += 1
                continue
            pos = (row.get("primary_position") or "MC").strip().upper()
            if pos not in POSITIONS:
                pos = "MC"
            ncode = (row.get("nation_code") or "ENG").strip().upper()
            nid = nations.get(ncode, next(iter(nations.values())))

            club_key = (row.get("club_short") or row.get("club_name") or "").strip()
            cid = clubs_by_short.get(club_key.upper()) or clubs_by_name.get(club_key.lower())
            squad_status = (row.get("squad_status") or ("senior" if cid else "free_agent")).strip().lower()
            if squad_status not in ("senior", "u18", "u15", "free_agent"):
                squad_status = "senior" if cid else "free_agent"

            age = max(13, min(42, int(row.get("age") or 22)))
            ca = max(40, min(200, int(row.get("ca") or 125)))
            pa = max(ca, min(200, int(row.get("pa") or max(ca, 145))))

            overrides: dict[str, int] = {}
            for a in ALL_ATTRS:
                if row.get(a) not in (None, ""):
                    overrides[a] = _normalize_attr_100(row[a])

            traits = [t.strip() for t in (row.get("traits") or "").split("|") if t.strip()]
            u_skills = [u.strip() for u in (row.get("unique_skills") or "").split("|") if u.strip()]
            rows_to_insert.append(
                _build_player_tuple(
                    first_name=fn,
                    last_name=ln,
                    nation_id=nid,
                    club_id=cid,
                    squad_status=squad_status,
                    age=age,
                    season_year=season_year,
                    pos=pos,
                    ca=ca,
                    pa=pa,
                    rng=rng,
                    origin_pack=origin_pack,
                    pack_notes=(row.get("pack_notes") or "Imported Custom Database").strip(),
                    preferred_foot=(row.get("preferred_foot") or "Right").strip(),
                    height_cm=int(row.get("height_cm") or 178),
                    secondary_positions=(row.get("secondary_positions") or "").strip(),
                    traits=traits,
                    unique_skills=u_skills,
                    attr_overrides=overrides,
                )
            )

    if rows_to_insert:
        db.executemany(PLAYER_INSERT_SQL, rows_to_insert, commit=True)

    return {"imported": len(rows_to_insert), "skipped": skipped, "origin_pack": origin_pack}
