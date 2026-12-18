"""Starlette REST API for The Football (1908 Era, 1-100 Scale, Club Profiles, Haggling, Blind Scouting, AI Interviews, EN/VI/FR)."""
from __future__ import annotations

import json
import tempfile
import traceback
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from backend.constants import (
    CONTRACT_PERKS,
    DELEGATION_PRESETS,
    FORMATIONS,
    GK_ATTRS,
    MENTALITY_LEVELS,
    MENTAL_ATTRS,
    PHYSICAL_ATTRS,
    POSITIONS,
    ROLES_BY_POSITION,
    TACTICAL_PRESETS,
    TECHNICAL_ATTRS,
    TOUCHLINE_SHOUTS,
    TRAINING_FOCUSES,
    UNIQUE_SKILLS_EFFECTS,
    WEATHER_CONDITIONS,
)
from backend.db.database import PROJECT_ROOT, SAVES_DIR, Database, ensure_dirs, list_saves, sanitize_save_filename
from backend.engine.match_engine import LiveMatchEngine
from backend.generators.world_data import CLUB_LORE, LEAGUES_CLUBS
from backend.generators.world_gen import auto_pick_club_lineup, generate_world
from backend.i18n import TRANSLATIONS
from backend.importers.csv_importer import import_players_from_csv
from backend.systems.delegation import get_delegation, update_delegation
from backend.systems.interviews import answer_interview, create_interview
from backend.systems.loans import (
    accept_loan_out,
    exercise_loan_buy_option,
    offer_player_for_loan,
    recall_loaned_player,
    request_loan_in,
)
from backend.systems.tactics_fit import calculate_role_suitability, form_label
from backend.systems.management import (
    counter_negotiation,
    deliver_team_talk,
    dispatch_scout_mission,
    get_data_hub_analytics,
    get_negotiation_detail,
    is_player_scouted,
    list_active_negotiations,
    mask_player_if_unscouted,
    offer_player_to_clubs,
    promote_or_move_player,
    release_retained_player,
    resolve_union_strike,
    set_player_training_focus,
    start_buy_negotiation,
)
from backend.world.season_manager import advance_world, generate_season_fixtures, get_league_table

FRONTEND_DIR = PROJECT_ROOT / "frontend"


class AppState:
    def __init__(self) -> None:
        self.db: Database | None = None
        self.live_match: LiveMatchEngine | None = None

    def require_db(self) -> Database:
        if self.db is None:
            raise RuntimeError("No active save loaded.")
        return self.db

    def user_club_id(self) -> int:
        return int(self.require_db().get_meta("user_club_id", "1") or "1")


STATE = AppState()


def _error(msg: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=status)


def _apply_name_mode(p: dict[str, Any], name_mode: str) -> dict[str, Any]:
    if name_mode == "procedural" and p.get("alt_first_name"):
        p["display_first_name"] = p["alt_first_name"]
        p["display_last_name"] = p["alt_last_name"]
    else:
        p["display_first_name"] = p["first_name"]
        p["display_last_name"] = p["last_name"]
    return p


def _club_catalog_preview() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for ncode, cfg in LEAGUES_CLUBS.items():
        for tier, key in ((1, "tier1"), (2, "tier2")):
            league_name = cfg["t1_name"] if tier == 1 else cfg["t2_name"]
            for name, short, pcol, scol, rep, stad, cap, city in cfg[key]:
                lore = CLUB_LORE.get(short)
                items.append({
                    "nation": ncode, "league": league_name, "tier": tier,
                    "name": name, "short_name": short, "city": city,
                    "founded": lore[1] if lore else 1888,
                    "primary_color": pcol, "secondary_color": scol,
                    "reputation": rep, "stadium": stad, "capacity": cap,
                })
    return items


async def index_page(request: Request):
    return FileResponse(FRONTEND_DIR / "index.html")


async def api_constants(request: Request):
    return JSONResponse({
        "positions": POSITIONS,
        "technical_attrs": TECHNICAL_ATTRS,
        "mental_attrs": MENTAL_ATTRS,
        "physical_attrs": PHYSICAL_ATTRS,
        "gk_attrs": GK_ATTRS,
        "formations": FORMATIONS,
        "roles_by_position": ROLES_BY_POSITION,
        "tactical_presets": TACTICAL_PRESETS,
        "mentality_levels": MENTALITY_LEVELS,
        "touchline_shouts": TOUCHLINE_SHOUTS,
        "training_focuses": TRAINING_FOCUSES,
        "unique_skills_info": UNIQUE_SKILLS_EFFECTS,
        "weather_conditions": WEATHER_CONDITIONS,
        "contract_perks": CONTRACT_PERKS,
        "delegation_presets": DELEGATION_PRESETS,
        "translations": TRANSLATIONS,
        "club_catalog": _club_catalog_preview(),
    })


async def api_list_saves(request: Request):
    return JSONResponse({"saves": list_saves()})


async def api_new_game(request: Request):
    body = await request.json()
    save_name = (body.get("save_name") or "The Football 1908").strip()
    manager_name = (body.get("manager_name") or "Manager").strip()
    club_short = (body.get("club_short") or "MNU").strip().upper()
    name_mode = (body.get("name_mode") or "historical").strip().lower()
    language = (body.get("language") or "en").strip().lower()
    anime_enabled = bool(body.get("anime_pack_enabled", True))
    anime_sources = body.get("anime_sources") or ["blue_lock", "ao_ashi", "captain_tsubasa"]
    season_year = int(body.get("season_year") or 1908)

    ensure_dirs()
    fname = sanitize_save_filename(save_name)
    save_path = SAVES_DIR / fname
    counter = 1
    while save_path.exists():
        save_path = SAVES_DIR / f"{Path(fname).stem}_{counter}.db"
        counter += 1

    if STATE.db:
        STATE.db.close()
    STATE.live_match = None

    db = Database(save_path)
    gen_info = generate_world(
        db=db, save_name=save_name, manager_name=manager_name, season_year=season_year,
        name_mode=name_mode, anime_pack_enabled=anime_enabled, anime_sources=anime_sources, language=language,
    )
    club = db.query_one("SELECT * FROM clubs WHERE short_name = ?", (club_short,))
    if not club:
        club = db.query_one("SELECT * FROM clubs ORDER BY reputation DESC LIMIT 1")
    assert club is not None
    db.set_meta("user_club_id", club["id"])
    db.execute("UPDATE clubs SET manager_name = ? WHERE id = ?", (manager_name, club["id"]))

    fx_count = generate_season_fixtures(db, season_year)

    start_date = gen_info["start_date"]
    db.add_inbox(
        msg_date=start_date,
        sender="Board of Directors",
        subject=f"Welcome to {club['name']} ({season_year}) — {manager_name} Appointed!",
        body=(
            f"The Board welcomes you to {club['name']} ({club['city']}, Est. {club['founded_year']}).\n\n"
            f"• Board Target: {club['board_expectation']}\n"
            f"• Transfer Budget: £{club['transfer_budget']:,} | Wage Budget: £{club['wage_budget']:,}/wk\n"
            f"• 1908 Era Rules Active: Pre-Bosman Retain & Transfer, Blind Rail Scouting, Muddy Pitch Weather, & Charlie Roberts's Players' Union tensions!\n"
            f"• Expanded Academies: 14 U18 Youth + 14 U15 Academy prospects at your club."
        ),
        category="board",
    )
    # Create introductory Appointment Press Conference!
    create_interview(
        db=db,
        event_date=start_date,
        event_type="board",
        title=f"Introductory Press Conference at {club['name']}",
        journalist="Arthur Pendelton — The Athletic News (1908)",
        question=(
            f"Welcome to {club['city']}, {manager_name}! Taking over {club['name']} in 1908 amid rising Players' Union "
            f"tensions and fierce competition — what is your football philosophy and ambition for this season?"
        ),
        options=[
            {"id": "attack", "tone": "Passionate", "text": "We will play bold, attacking football and challenge for silverware immediately!", "effects": {"squad_morale": 6, "board": 4, "union": -2}},
            {"id": "youth", "tone": "Visionary", "text": "Our expanded U15 & U18 Academies will be the lifeblood of this club's dynasty.", "effects": {"squad_morale": 4, "board": 5, "union": -3}},
            {"id": "tactical", "tone": "Calm", "text": "Discipline, combination passing, and smart scouting by rail will bring sustainable success.", "effects": {"squad_morale": 3, "board": 4, "union": -2}},
            {"id": "tough", "tone": "Assertive", "text": "Talk is cheap — judge us on the muddy pitches this winter.", "effects": {"squad_morale": 2, "board": 2, "union": 0}},
        ],
    )

    STATE.db = db
    return JSONResponse({
        "ok": True, "filename": save_path.name, "generated": gen_info,
        "fixtures_scheduled": fx_count, "state": _build_game_state(db),
    })


async def api_load_game(request: Request):
    body = await request.json()
    save_path = SAVES_DIR / Path((body.get("filename") or "").strip()).name
    if not save_path.exists():
        return _error(f"Save file not found: {save_path.name}", 404)
    if STATE.db:
        STATE.db.close()
    STATE.live_match = None
    STATE.db = Database(save_path)
    return JSONResponse({"ok": True, "state": _build_game_state(STATE.db)})


async def api_update_settings(request: Request):
    db = STATE.require_db()
    body = await request.json()
    if body.get("name_mode") in ("historical", "procedural"):
        db.set_meta("name_mode", body["name_mode"])
    if body.get("language") in ("en", "vi", "fr"):
        db.set_meta("language", body["language"])
    return JSONResponse({"ok": True, "state": _build_game_state(db)})


def _build_game_state(db: Database) -> dict[str, Any]:
    meta = db.get_all_meta()
    cid = int(meta.get("user_club_id", "1"))
    season = int(meta.get("season_year", "1908"))
    cur_date = meta.get("current_date", f"{season}-07-15")
    club = db.query_one(
        """
        SELECT c.*, comp.name AS league_name, comp.short_name AS league_short, n.name AS nation_name, n.code AS nation_code
        FROM clubs c JOIN competitions comp ON c.league_id = comp.id JOIN nations n ON c.nation_id = n.id
        WHERE c.id = ?
        """,
        (cid,),
    )
    unread = db.query_one("SELECT COUNT(*) AS cnt FROM inbox_messages WHERE is_read = 0")["cnt"]
    pending_interviews = db.query_one("SELECT COUNT(*) AS cnt FROM interviews WHERE answered = 0")["cnt"]
    striking_players = db.query_one("SELECT COUNT(*) AS cnt FROM players WHERE club_id = ? AND on_strike = 1", (cid,))["cnt"]
    active_scouts = db.query_one("SELECT COUNT(*) AS cnt FROM scout_assignments WHERE status = 'in_transit'")["cnt"]
    active_negs = db.query_one(
        "SELECT COUNT(*) AS cnt FROM negotiations WHERE stage IN ('club', 'agent') AND (buying_club_id = ? OR selling_club_id = ?)",
        (cid, cid),
    )["cnt"]

    next_fx = db.query_one(
        """
        SELECT f.id, f.match_date, f.round_name, f.home_club_id, f.away_club_id,
               c.name AS comp_name, c.short_name AS comp_short,
               hc.name AS home_name, hc.short_name AS home_short, hc.primary_color AS home_color,
               ac.name AS away_name, ac.short_name AS away_short, ac.primary_color AS away_color
        FROM fixtures f JOIN competitions c ON f.competition_id = c.id
        JOIN clubs hc ON f.home_club_id = hc.id JOIN clubs ac ON f.away_club_id = ac.id
        WHERE f.played = 0 AND (f.home_club_id = ? OR f.away_club_id = ?)
        ORDER BY f.match_date ASC, f.id ASC LIMIT 1
        """,
        (cid, cid),
    )
    table = get_league_table(db, club["league_id"], season) if club else []
    user_pos = next((r["pos"] for r in table if r["club_id"] == cid), 1)
    user_pts = next((r["points"] for r in table if r["club_id"] == cid), 0)
    squad_counts = {
        r["squad_status"]: r["cnt"]
        for r in db.query_all("SELECT squad_status, COUNT(*) AS cnt FROM players WHERE club_id = ? GROUP BY squad_status", (cid,))
    }
    squad_counts["loaned_out"] = db.query_one(
        "SELECT COUNT(*) AS cnt FROM players WHERE parent_club_id = ?", (cid,)
    )["cnt"]

    return {
        "save_name": meta.get("save_name", "The Football"),
        "manager_name": meta.get("manager_name", "Manager"),
        "current_date": cur_date,
        "season_year": season,
        "name_mode": meta.get("name_mode", "historical"),
        "language": meta.get("language", "en"),
        "anime_pack_enabled": meta.get("anime_pack_enabled", "0") == "1",
        "union_tension": int(meta.get("union_tension", "48")),
        "striking_players": striking_players,
        "active_scouts": active_scouts,
        "active_negotiations": active_negs,
        "pending_interviews": pending_interviews,
        "club": club,
        "league_pos": user_pos,
        "league_points": user_pts,
        "unread_inbox": unread,
        "next_fixture": next_fx,
        "is_matchday": bool(next_fx and next_fx["match_date"] == cur_date),
        "squad_counts": squad_counts,
        "delegation": get_delegation(db),
        "manager_context": json.loads(meta.get("manager_context_json", "{}") or "{}"),
        "has_active_match": STATE.live_match is not None and not STATE.live_match.committed,
    }


async def api_game_state(request: Request):
    if STATE.db is None:
        return JSONResponse({"loaded": False, "saves": list_saves()})
    return JSONResponse({"loaded": True, "state": _build_game_state(STATE.db)})


async def api_continue(request: Request):
    db = STATE.require_db()
    body = await request.json() if request.headers.get("content-length") else {}
    res = advance_world(db, max_days=int(body.get("max_days", 14)))
    res["state"] = _build_game_state(db)
    return JSONResponse(res)


async def api_inbox(request: Request):
    db = STATE.require_db()
    return JSONResponse({"messages": db.query_all("SELECT * FROM inbox_messages ORDER BY msg_date DESC, id DESC LIMIT 70")})


async def api_inbox_read(request: Request):
    db = STATE.require_db()
    db.execute("UPDATE inbox_messages SET is_read = 1 WHERE id = ?", (int(request.path_params["msg_id"]),))
    return JSONResponse({"ok": True})


async def api_club_profile(request: Request):
    """Full Club Home Page: Info, City, Founded, Manager, Honors, History, Standings, Competitions & Squads."""
    db = STATE.require_db()
    cid = int(request.path_params["club_id"])
    season = int(db.get_meta("season_year", "1908") or "1908")
    name_mode = db.get_meta("name_mode", "historical") or "historical"
    user_cid = STATE.user_club_id()

    club = db.query_one(
        """
        SELECT c.*, n.name AS nation_name, n.code AS nation_code,
               comp.name AS league_name, comp.short_name AS league_short, comp.tier AS league_tier
        FROM clubs c
        JOIN nations n ON c.nation_id = n.id
        JOIN competitions comp ON c.league_id = comp.id
        WHERE c.id = ?
        """,
        (cid,),
    )
    if not club:
        return _error("Club not found", 404)
    club["honors"] = json.loads(club.get("honors_json") or "[]")

    table = get_league_table(db, club["league_id"], season)
    standing = next((r for r in table if r["club_id"] == cid), None)

    comps = db.query_all(
        """
        SELECT DISTINCT c.id, c.name, c.short_name, c.comp_type
        FROM fixtures f JOIN competitions c ON f.competition_id = c.id
        WHERE f.season_year = ? AND (f.home_club_id = ? OR f.away_club_id = ?)
        """,
        (season, cid, cid),
    )

    recent_fx = db.query_all(
        """
        SELECT f.match_date, f.round_name, f.played, f.home_club_id, f.away_club_id,
               f.home_goals, f.away_goals, hc.short_name AS home_short, ac.short_name AS away_short,
               c.short_name AS comp_short
        FROM fixtures f
        JOIN clubs hc ON f.home_club_id = hc.id
        JOIN clubs ac ON f.away_club_id = ac.id
        JOIN competitions c ON f.competition_id = c.id
        WHERE f.season_year = ? AND (f.home_club_id = ? OR f.away_club_id = ?)
        ORDER BY f.played DESC, f.match_date DESC LIMIT 10
        """,
        (season, cid, cid),
    )

    players = db.query_all(
        """
        SELECT p.id, p.first_name, p.last_name, p.alt_first_name, p.alt_last_name, p.age,
               p.primary_position, p.squad_status, p.ca, p.pa, p.market_value, p.wage,
               p.goals, p.assists, p.apps, p.origin_pack, p.retained_status, p.on_strike,
               n.code AS nation_code
        FROM players p JOIN nations n ON p.nation_id = n.id
        WHERE p.club_id = ?
        ORDER BY CASE p.squad_status WHEN 'senior' THEN 1 WHEN 'u18' THEN 2 ELSE 3 END, p.ca DESC
        """,
        (cid,),
    )
    scouted_ids = {r["player_id"] for r in db.query_all("SELECT player_id FROM scouted_players")}
    for p in players:
        _apply_name_mode(p, name_mode)
        sc = (cid == user_cid) or (p["id"] in scouted_ids)
        p["is_scouted"] = sc
        if not sc:
            p["ca_display"] = f"{max(40, p['ca'] - 12)}-{min(200, p['ca'] + 12)}"
            p["pa_display"] = "?"

    past_titles = db.query_all(
        """
        SELECT sh.season_year, c.name AS comp_name
        FROM season_history sh JOIN competitions c ON sh.competition_id = c.id
        WHERE sh.champion_club_id = ?
        ORDER BY sh.season_year DESC
        """,
        (cid,),
    )

    return JSONResponse({
        "club": club,
        "standing": standing,
        "competitions": comps,
        "recent_fixtures": recent_fx,
        "players": players,
        "season_titles": past_titles,
        "is_user_club": cid == user_cid,
    })


async def api_club_squad(request: Request):
    db = STATE.require_db()
    club_id = int(request.path_params["club_id"])
    status = request.query_params.get("status", "senior")
    name_mode = db.get_meta("name_mode", "historical") or "historical"
    if status == "loaned_out":
        players = db.query_all(
            """
            SELECT p.*, n.code AS nation_code, n.name AS nation_name,
                   c.name AS loaned_to_club, c.id AS loaned_to_club_id
            FROM players p
            JOIN nations n ON p.nation_id = n.id
            LEFT JOIN clubs c ON p.club_id = c.id
            WHERE p.parent_club_id = ?
            ORDER BY p.ca DESC
            """,
            (club_id,),
        )
    elif status == "all":
        players = db.query_all(
            """
            SELECT p.*, n.code AS nation_code, n.name AS nation_name,
                   pc.name AS parent_club_name
            FROM players p
            JOIN nations n ON p.nation_id = n.id
            LEFT JOIN clubs pc ON p.parent_club_id = pc.id
            WHERE p.club_id = ?
            ORDER BY CASE p.squad_status WHEN 'senior' THEN 1 WHEN 'u18' THEN 2 ELSE 3 END, p.ca DESC
            """,
            (club_id,),
        )
    else:
        players = db.query_all(
            """
            SELECT p.*, n.code AS nation_code, n.name AS nation_name,
                   pc.name AS parent_club_name
            FROM players p
            JOIN nations n ON p.nation_id = n.id
            LEFT JOIN clubs pc ON p.parent_club_id = pc.id
            WHERE p.club_id = ? AND p.squad_status = ?
            ORDER BY p.ca DESC
            """,
            (club_id, status),
        )
    for p in players:
        _apply_name_mode(p, name_mode)
        p["traits"] = json.loads(p.get("traits_json") or "[]")
        p["unique_skills"] = json.loads(p.get("unique_skills_json") or "[]")
        p["recent_ratings"] = json.loads(p.get("recent_ratings_json") or "[]")
        p["contract_perks"] = json.loads(p.get("contract_perks_json") or "[]")
        fl, fc = form_label(int(p.get("form_score", 68)), p["recent_ratings"])
        p["form_label"], p["form_color"] = fl, fc
        p["avg_rating"] = round(p["rating_sum"] / p["apps"], 2) if p["apps"] > 0 else 0.0
    club = db.query_one("SELECT * FROM clubs WHERE id = ?", (club_id,))
    return JSONResponse({"club": club, "players": players})


async def api_player_detail(request: Request):
    db = STATE.require_db()
    pid = int(request.path_params["player_id"])
    name_mode = db.get_meta("name_mode", "historical") or "historical"
    p = db.query_one(
        """
        SELECT p.*, n.name AS nation_name, n.code AS nation_code,
               c.name AS club_name, c.short_name AS club_short, c.primary_color AS club_color, c.city AS club_city,
               pc.name AS parent_club_name
        FROM players p
        JOIN nations n ON p.nation_id = n.id
        LEFT JOIN clubs c ON p.club_id = c.id
        LEFT JOIN clubs pc ON p.parent_club_id = pc.id
        WHERE p.id = ?
        """,
        (pid,),
    )
    if not p:
        return _error("Player not found", 404)
    _apply_name_mode(p, name_mode)
    p["traits"] = json.loads(p.get("traits_json") or "[]")
    p["unique_skills"] = json.loads(p.get("unique_skills_json") or "[]")
    p["recent_ratings"] = json.loads(p.get("recent_ratings_json") or "[]")
    p["contract_perks"] = json.loads(p.get("contract_perks_json") or "[]")
    fl, fc = form_label(int(p.get("form_score", 68)), p["recent_ratings"])
    p["form_label"], p["form_color"] = fl, fc
    p["avg_rating"] = round(p["rating_sum"] / p["apps"], 2) if p["apps"] > 0 else 0.0
    user_cid = STATE.user_club_id()
    p["is_user_player"] = p["club_id"] == user_cid
    p["is_user_owned_loaned_out"] = p.get("parent_club_id") == user_cid
    p["is_loaned_in_to_user"] = (p["club_id"] == user_cid and p.get("parent_club_id") is not None)
    scouted = is_player_scouted(db, user_cid, p) or p["is_user_owned_loaned_out"]
    masked = mask_player_if_unscouted(p, scouted)
    in_transit = db.query_one("SELECT * FROM scout_assignments WHERE player_id = ? AND status = 'in_transit'", (pid,))
    masked["scout_in_transit"] = in_transit
    return JSONResponse({"player": masked})


async def api_player_move(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        return JSONResponse({"ok": True, **promote_or_move_player(db, STATE.user_club_id(), int(request.path_params["player_id"]), body.get("squad_status", "senior"))})
    except ValueError as exc:
        return _error(str(exc))


async def api_player_training(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        return JSONResponse({"ok": True, **set_player_training_focus(db, STATE.user_club_id(), int(request.path_params["player_id"]), body.get("training_focus", "Balanced"))})
    except ValueError as exc:
        return _error(str(exc))


async def api_player_release(request: Request):
    db = STATE.require_db()
    try:
        res = release_retained_player(db, STATE.user_club_id(), int(request.path_params["player_id"]))
        return JSONResponse({**res, "state": _build_game_state(db)})
    except ValueError as exc:
        return _error(str(exc))


async def api_player_offer_clubs(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = offer_player_to_clubs(db, STATE.user_club_id(), int(request.path_params["player_id"]), int(body.get("asking_price", 500_000)))
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_scout_dispatch(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = dispatch_scout_mission(db, STATE.user_club_id(), int(body["player_id"]))
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_scout_assignments(request: Request):
    db = STATE.require_db()
    rows = db.query_all(
        """
        SELECT sa.*, p.first_name, p.last_name, p.primary_position, p.age, c.name AS club_name
        FROM scout_assignments sa
        JOIN players p ON sa.player_id = p.id
        LEFT JOIN clubs c ON p.club_id = c.id
        ORDER BY CASE sa.status WHEN 'in_transit' THEN 0 ELSE 1 END, sa.id DESC
        LIMIT 30
        """
    )
    return JSONResponse({"assignments": rows})


async def api_union_resolve(request: Request):
    db = STATE.require_db()
    body = await request.json()
    res = resolve_union_strike(db, STATE.user_club_id(), body.get("action", "concede"))
    res["state"] = _build_game_state(db)
    return JSONResponse(res)


async def api_team_talk(request: Request):
    db = STATE.require_db()
    body = await request.json()
    return JSONResponse({"ok": True, **deliver_team_talk(db, STATE.user_club_id(), body.get("tone", "calm"))})


async def api_get_tactics(request: Request):
    db = STATE.require_db()
    cid = STATE.user_club_id()
    name_mode = db.get_meta("name_mode", "historical") or "historical"
    club = db.query_one("SELECT tactic_json FROM clubs WHERE id = ?", (cid,))
    tactic = json.loads(club["tactic_json"]) if club and club["tactic_json"] else auto_pick_club_lineup(db, cid)
    players = db.query_all(
        """
        SELECT * FROM players
        WHERE club_id = ? AND squad_status IN ('senior', 'u18', 'u15')
        ORDER BY CASE squad_status WHEN 'senior' THEN 1 WHEN 'u18' THEN 2 ELSE 3 END, ca DESC
        """,
        (cid,),
    )
    slim_players = []
    for p in players:
        _apply_name_mode(p, name_mode)
        fl, fc = form_label(int(p.get("form_score", 68)), json.loads(p.get("recent_ratings_json") or "[]"))
        slim_players.append({
            "id": p["id"], "first_name": p["first_name"], "last_name": p["last_name"],
            "display_first_name": p["display_first_name"], "display_last_name": p["display_last_name"],
            "primary_position": p["primary_position"], "secondary_positions": p["secondary_positions"],
            "age": p["age"], "ca": p["ca"], "pa": p["pa"], "fitness": p["fitness"], "morale": p["morale"],
            "sharpness": p["sharpness"], "form_score": p.get("form_score", 68), "form_label": fl, "form_color": fc,
            "team_chemistry": p.get("team_chemistry", 76), "tactical_familiarity": p.get("tactical_familiarity", 74),
            "injury_days": p["injury_days"], "injury_type": p["injury_type"], "rehab_phase": p.get("rehab_phase", "fit"),
            "on_strike": p["on_strike"], "squad_status": p["squad_status"], "origin_pack": p["origin_pack"],
        })

    # Precompute Role & Position Suitability ranking per tactical slot (most suitable first, NOT raw CA!)
    slot_rankings: list[list[dict[str, Any]]] = []
    for sl in tactic.get("slots", []):
        ranked = []
        for raw_p, sp in zip(players, slim_players):
            suit = calculate_role_suitability(raw_p, sl["pos"], sl.get("role", "Central Midfielder"), sl.get("duty", "Support"))
            unavail = raw_p["injury_days"] > 0 or raw_p["on_strike"] > 0
            ranked.append({
                "player_id": sp["id"], "fit_score": suit["fit_score"], "pos_label": suit["pos_label"],
                "pos_familiarity": suit["pos_familiarity"], "unavailable": unavail,
            })
        ranked.sort(key=lambda r: (0 if not r["unavailable"] else -1, r["fit_score"]), reverse=True)
        slot_rankings.append(ranked)

    return JSONResponse({"tactic": tactic, "players": slim_players, "slot_rankings": slot_rankings})


async def api_tactics_fit_ranking(request: Request):
    """Return user squad ranked by Role & Position suitability for any dynamic slot/role/duty."""
    db = STATE.require_db()
    body = await request.json()
    pos = body.get("pos", "MC")
    role = body.get("role", "Central Midfielder")
    duty = body.get("duty", "Support")
    players = db.query_all("SELECT * FROM players WHERE club_id = ? AND squad_status IN ('senior', 'u18', 'u15')", (STATE.user_club_id(),))
    ranked = []
    for p in players:
        suit = calculate_role_suitability(p, pos, role, duty)
        unavail = p["injury_days"] > 0 or p["on_strike"] > 0
        ranked.append({"player_id": p["id"], "fit_score": suit["fit_score"], "pos_label": suit["pos_label"], "unavailable": unavail})
    ranked.sort(key=lambda r: (0 if not r["unavailable"] else -1, r["fit_score"]), reverse=True)
    return JSONResponse({"ranked": ranked})


async def api_save_tactics(request: Request):
    db = STATE.require_db()
    body = await request.json()
    tactic = body.get("tactic")
    if not tactic or "slots" not in tactic:
        return _error("Invalid tactic payload")
    db.execute("UPDATE clubs SET tactic_json = ? WHERE id = ?", (json.dumps(tactic), STATE.user_club_id()))
    return JSONResponse({"ok": True, "tactic": tactic})


async def api_autopick_tactics(request: Request):
    db = STATE.require_db()
    body = await request.json() if request.headers.get("content-length") else {}
    save_flag = bool(body.get("save", True))
    tactic = auto_pick_club_lineup(db, STATE.user_club_id(), rotate_tired=bool(body.get("rotate_tired", False)), save_to_db=save_flag)
    if save_flag:
        db.conn.commit()
    return JSONResponse({"ok": True, "tactic": tactic})


async def api_match_start(request: Request):
    db = STATE.require_db()
    body = await request.json()
    fixture_id = int(body.get("fixture_id"))
    temp_tactic = body.get("temp_tactic")  # Temporary pre-match lineup (never overwrites saved club tactic!)
    if STATE.live_match and STATE.live_match.fixture_id == fixture_id and not STATE.live_match.committed and not temp_tactic:
        return JSONResponse({"ok": True, "match": STATE.live_match.get_snapshot()})
    eng = LiveMatchEngine(db, fixture_id, user_club_id=STATE.user_club_id(), temp_user_tactic=temp_tactic)
    STATE.live_match = eng
    return JSONResponse({"ok": True, "match": eng.get_snapshot()})


async def api_match_step(request: Request):
    if not STATE.live_match:
        return _error("No active live match")
    body = await request.json() if request.headers.get("content-length") else {}
    snap = STATE.live_match.step_batch(ticks=int(body.get("ticks", 4)))
    if STATE.live_match.finished and not STATE.live_match.committed:
        snap = STATE.live_match.commit_to_db(user_club_id=STATE.user_club_id())
    return JSONResponse({"ok": True, "match": snap})


async def api_match_instant(request: Request):
    db = STATE.require_db()
    body = await request.json() if request.headers.get("content-length") else {}
    if body.get("fixture_id"):
        STATE.live_match = LiveMatchEngine(
            db, int(body["fixture_id"]), user_club_id=STATE.user_club_id(), temp_user_tactic=body.get("temp_tactic")
        )
    if not STATE.live_match:
        return _error("No match specified for Instant Result")
    STATE.live_match.simulate_to_end()
    snap = STATE.live_match.commit_to_db(user_club_id=STATE.user_club_id())
    return JSONResponse({"ok": True, "match": snap, "state": _build_game_state(db)})


async def api_match_shout(request: Request):
    if not STATE.live_match:
        return _error("No active live match")
    body = await request.json()
    side = "home" if STATE.live_match.home_club["id"] == STATE.user_club_id() else "away"
    msg = STATE.live_match.apply_shout(side, body.get("shout_id", "encourage"))
    return JSONResponse({"ok": True, "message": msg, "match": STATE.live_match.get_snapshot()})


async def api_match_tactic(request: Request):
    if not STATE.live_match:
        return _error("No active live match")
    body = await request.json()
    side = "home" if STATE.live_match.home_club["id"] == STATE.user_club_id() else "away"
    STATE.live_match.update_live_tactic(side, body)
    return JSONResponse({"ok": True, "match": STATE.live_match.get_snapshot()})


async def api_match_sub(request: Request):
    if not STATE.live_match:
        return _error("No active live match")
    body = await request.json()
    side = "home" if STATE.live_match.home_club["id"] == STATE.user_club_id() else "away"
    try:
        res = STATE.live_match.make_substitution(
            side, int(body["out_player_id"]), int(body["in_player_id"]),
            role=body.get("role"), duty=body.get("duty"),
        )
        return JSONResponse({"ok": True, "sub": res, "match": STATE.live_match.get_snapshot()})
    except ValueError as exc:
        return _error(str(exc))


async def api_match_swap_positions(request: Request):
    if not STATE.live_match:
        return _error("No active live match")
    body = await request.json()
    side = "home" if STATE.live_match.home_club["id"] == STATE.user_club_id() else "away"
    try:
        res = STATE.live_match.swap_pitch_positions(side, int(body["player_a_id"]), int(body["player_b_id"]))
        return JSONResponse({"ok": True, **res, "match": STATE.live_match.get_snapshot()})
    except ValueError as exc:
        return _error(str(exc))


async def api_match_player_role(request: Request):
    if not STATE.live_match:
        return _error("No active live match")
    body = await request.json()
    side = "home" if STATE.live_match.home_club["id"] == STATE.user_club_id() else "away"
    try:
        res = STATE.live_match.update_player_role(side, int(body["player_id"]), body["role"], body["duty"])
        return JSONResponse({"ok": True, **res, "match": STATE.live_match.get_snapshot()})
    except ValueError as exc:
        return _error(str(exc))


async def api_get_delegation(request: Request):
    return JSONResponse({"delegation": get_delegation(STATE.require_db())})


async def api_update_delegation(request: Request):
    db = STATE.require_db()
    deleg = update_delegation(db, await request.json())
    return JSONResponse({"ok": True, "delegation": deleg, "state": _build_game_state(db)})


async def api_player_renew(request: Request):
    """Renew an existing club player's contract (Duration 1-5y + Wage + Bonuses + Support Perks — no playing time promise)."""
    db = STATE.require_db()
    pid = int(request.path_params["player_id"])
    body = await request.json()
    p = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ?", (pid, STATE.user_club_id()))
    if not p:
        return _error("Player not found in your club.", 404)
    years = max(1, min(5, int(body.get("contract_years", 3))))
    wage = max(500, int(body.get("wage", p["wage"])))
    g_bonus = max(0, int(body.get("goal_bonus", 0)))
    app_bonus = max(0, int(body.get("appearance_bonus", 0)))
    perks = body.get("perks") or []
    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    perk_map = {pk["id"]: pk for pk in CONTRACT_PERKS}
    perk_disc = sum(perk_map[k]["wage_discount"] for k in perks if k in perk_map)
    perk_cost = sum(perk_map[k]["cost"] for k in perks if k in perk_map)
    perk_mor = sum(perk_map[k]["morale_bonus"] for k in perks if k in perk_map)
    req_wage = int(p["wage"] * 1.12 * (1.0 - min(0.28, perk_disc)))
    if wage < req_wage * 0.90:
        return JSONResponse({"ok": False, "reason": f"Agent rejected renewal. Client expects at least £{req_wage:,}/wk (or add support perks)."})
    new_exp = f"{int(cur_date[:4]) + years}-06-30"
    db.execute(
        """
        UPDATE players
        SET wage = ?, contract_expiry = ?, retained_status = 'contracted',
            goal_bonus = ?, appearance_bonus = ?, contract_perks_json = ?,
            morale = MIN(100, morale + ?)
        WHERE id = ?
        """,
        (wage, new_exp, g_bonus, app_bonus, json.dumps(perks), 6 + perk_mor, pid),
        commit=False,
    )
    if perk_cost > 0:
        db.execute("UPDATE clubs SET balance = balance - ? WHERE id = ?", (perk_cost, STATE.user_club_id()), commit=False)
    db.conn.commit()
    return JSONResponse({"ok": True, "contract_expiry": new_exp, "reason": f"Contract renewed until {new_exp} (£{wage:,}/wk)!", "state": _build_game_state(db)})


async def api_competitions(request: Request):
    db = STATE.require_db()
    comps = db.query_all(
        """
        SELECT c.*, n.name AS nation_name, n.code AS nation_code
        FROM competitions c LEFT JOIN nations n ON c.nation_id = n.id
        ORDER BY CASE c.comp_type WHEN 'continental_cl' THEN 1 WHEN 'continental_el' THEN 2 WHEN 'league' THEN 3 ELSE 4 END,
                 c.tier ASC, c.reputation DESC
        """
    )
    return JSONResponse({"competitions": comps})


async def api_comp_table(request: Request):
    db = STATE.require_db()
    comp_id = int(request.path_params["comp_id"])
    season = int(db.get_meta("season_year", "1908") or "1908")
    comp = db.query_one("SELECT * FROM competitions WHERE id = ?", (comp_id,))
    if not comp:
        return _error("Competition not found", 404)
    table = get_league_table(db, comp_id, season) if comp["comp_type"] == "league" else []
    fixtures = db.query_all(
        """
        SELECT f.*, hc.name AS home_name, hc.short_name AS home_short, ac.name AS away_name, ac.short_name AS away_short
        FROM fixtures f JOIN clubs hc ON f.home_club_id = hc.id JOIN clubs ac ON f.away_club_id = ac.id
        WHERE f.competition_id = ? AND f.season_year = ?
        ORDER BY f.match_date ASC, f.id ASC LIMIT 120
        """,
        (comp_id, season),
    )
    if comp["comp_type"] == "league":
        scorers = db.query_all(
            """
            SELECT p.id, p.first_name || ' ' || p.last_name AS name, p.primary_position AS pos,
                   p.goals, p.assists, ROUND(p.xg_total, 2) AS xg, p.apps, p.origin_pack,
                   c.id AS club_id, c.short_name AS club_short, c.name AS club_name
            FROM players p JOIN clubs c ON p.club_id = c.id
            WHERE c.league_id = ? AND (p.goals > 0 OR p.assists > 0)
            ORDER BY p.goals DESC, p.assists DESC, p.xg_total DESC LIMIT 20
            """,
            (comp_id,),
        )
    else:
        scorers = db.query_all(
            """
            SELECT p.id, p.first_name || ' ' || p.last_name AS name, p.primary_position AS pos,
                   p.goals, p.assists, ROUND(p.xg_total, 2) AS xg, p.apps, p.origin_pack,
                   c.id AS club_id, c.short_name AS club_short, c.name AS club_name
            FROM players p JOIN clubs c ON p.club_id = c.id
            WHERE p.goals > 0 ORDER BY p.goals DESC, p.xg_total DESC LIMIT 20
            """
        )
    return JSONResponse({"competition": comp, "table": table, "fixtures": fixtures, "top_scorers": scorers})


async def api_scouting_search(request: Request):
    db = STATE.require_db()
    qp = request.query_params
    name_mode = db.get_meta("name_mode", "historical") or "historical"
    user_cid = STATE.user_club_id()

    q = (qp.get("q") or "").strip()
    pos = (qp.get("pos") or "").strip().upper()
    pack = (qp.get("pack") or "").strip().lower()
    status = (qp.get("status") or "").strip().lower()
    min_age, max_age = qp.get("min_age"), qp.get("max_age")
    min_ca, max_value = qp.get("min_ca"), qp.get("max_value")
    sort_by = qp.get("sort_by", "ca")
    sort_dir = "ASC" if (qp.get("sort_dir") or "desc").lower() == "asc" else "DESC"

    col_map = {
        "name": "p.last_name", "pos": "p.primary_position", "age": "p.age",
        "ca": "p.ca", "pa": "p.pa", "value": "p.market_value", "wage": "p.wage", "goals": "p.goals",
    }
    order_col = col_map.get(sort_by, "p.ca")

    clauses = ["1=1"]
    params: list[Any] = []
    if q:
        clauses.append("(LOWER(p.first_name || ' ' || p.last_name) LIKE ? OR LOWER(p.alt_first_name || ' ' || p.alt_last_name) LIKE ? OR LOWER(c.name) LIKE ?)")
        like = f"%{q.lower()}%"
        params.extend([like, like, like])
    if pos:
        clauses.append("(p.primary_position = ? OR p.secondary_positions LIKE ?)")
        params.extend([pos, f"%{pos}%"])
    if pack:
        if pack == "anime":
            clauses.append("p.origin_pack IN ('blue_lock', 'ao_ashi', 'captain_tsubasa')")
        else:
            clauses.append("p.origin_pack = ?")
            params.append(pack)
    if status:
        clauses.append("p.squad_status = ?")
        params.append(status)
    if min_age:
        clauses.append("p.age >= ?")
        params.append(int(min_age))
    if max_age:
        clauses.append("p.age <= ?")
        params.append(int(max_age))
    if min_ca:
        clauses.append("p.ca >= ?")
        params.append(int(min_ca))
    if max_value:
        clauses.append("p.market_value <= ?")
        params.append(int(max_value))

    sql = f"""
        SELECT p.id, p.first_name, p.last_name, p.alt_first_name, p.alt_last_name, p.age,
               p.primary_position, p.secondary_positions, p.ca, p.pa, p.market_value, p.wage,
               p.squad_status, p.origin_pack, p.pack_notes, p.retained_status, p.unique_skills_json,
               p.goals, p.assists, ROUND(p.xg_total, 2) AS xg, p.apps,
               n.code AS nation_code, c.id AS club_id, c.name AS club_name, c.short_name AS club_short
        FROM players p JOIN nations n ON p.nation_id = n.id LEFT JOIN clubs c ON p.club_id = c.id
        WHERE {' AND '.join(clauses)}
        ORDER BY {order_col} {sort_dir}, p.id ASC
        LIMIT 90
    """
    rows = db.query_all(sql, params)
    scouted_ids = {r["player_id"] for r in db.query_all("SELECT player_id FROM scouted_players")}
    in_transit_ids = {r["player_id"] for r in db.query_all("SELECT player_id FROM scout_assignments WHERE status = 'in_transit'")}
    for r in rows:
        _apply_name_mode(r, name_mode)
        sc = (r["club_id"] == user_cid) or (r["id"] in scouted_ids)
        r["is_scouted"] = sc
        r["in_transit"] = r["id"] in in_transit_ids
        r["unique_skills"] = json.loads(r.get("unique_skills_json") or "[]") if sc else []
        if not sc:
            r["ca_display"] = f"{max(40, r['ca'] - 12)}-{min(200, r['ca'] + 12)}"
            r["pa_display"] = "?"
    return JSONResponse({"players": rows, "count": len(rows)})


# Negotiations (Haggling Buy & Sell)
async def api_neg_list(request: Request):
    db = STATE.require_db()
    return JSONResponse({"negotiations": list_active_negotiations(db, STATE.user_club_id())})


async def api_neg_start(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        neg = start_buy_negotiation(
            db, STATE.user_club_id(), int(body["player_id"]),
            fee=int(body.get("fee", 0)),
            sell_on_pct=int(body.get("sell_on_pct", 0)),
            installments=int(body.get("installments", 0)),
        )
        return JSONResponse({"ok": True, "negotiation": neg, "state": _build_game_state(db)})
    except ValueError as exc:
        return _error(str(exc))


async def api_neg_counter(request: Request):
    db = STATE.require_db()
    neg_id = int(request.path_params["neg_id"])
    body = await request.json()
    try:
        neg = counter_negotiation(
            db, STATE.user_club_id(), neg_id,
            fee=body.get("fee"), sell_on_pct=body.get("sell_on_pct"),
            installments=body.get("installments"), wage_offer=body.get("wage_offer"),
            agent_fee=body.get("agent_fee"),
            contract_years=body.get("contract_years"),
            signing_bonus=body.get("signing_bonus"),
            goal_bonus=body.get("goal_bonus"),
            appearance_bonus=body.get("appearance_bonus"),
            perks=body.get("perks"),
        )
        return JSONResponse({"ok": True, "negotiation": neg, "state": _build_game_state(db)})
    except ValueError as exc:
        return _error(str(exc))


async def api_neg_walkaway(request: Request):
    db = STATE.require_db()
    neg_id = int(request.path_params["neg_id"])
    db.execute("UPDATE negotiations SET stage = 'collapsed' WHERE id = ?", (neg_id,))
    return JSONResponse({"ok": True, "state": _build_game_state(db)})


# Interviews & Press Conferences
async def api_interviews_list(request: Request):
    db = STATE.require_db()
    rows = db.query_all("SELECT * FROM interviews ORDER BY answered ASC, id DESC LIMIT 30")
    for r in rows:
        r["options"] = json.loads(r.get("options_json") or "[]")
    return JSONResponse({"interviews": rows})


async def api_interview_answer(request: Request):
    db = STATE.require_db()
    iv_id = int(request.path_params["iv_id"])
    body = await request.json()
    try:
        res = answer_interview(db, STATE.user_club_id(), iv_id, option_id=body.get("option_id"), custom_text=body.get("custom_text"))
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_loan_in(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = request_loan_in(
            db, STATE.user_club_id(), int(body["player_id"]),
            loan_fee=int(body.get("loan_fee", 0)),
            wage_pct=int(body.get("wage_pct", 100)),
            option_to_buy=int(body.get("option_to_buy", 0)),
            duration_seasons=int(body.get("duration_seasons", 1)),
        )
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_loan_offer_out(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = offer_player_for_loan(
            db, STATE.user_club_id(), int(body["player_id"]),
            loan_fee=int(body.get("loan_fee", 0)),
            wage_pct=int(body.get("wage_pct", 80)),
            option_to_buy=int(body.get("option_to_buy", 0)),
        )
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_loan_accept_out(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = accept_loan_out(
            db, STATE.user_club_id(), int(body["player_id"]), int(body["borrowing_club_id"]),
            loan_fee=int(body.get("loan_fee", 0)),
            wage_pct=int(body.get("wage_pct", 80)),
            option_to_buy=int(body.get("option_to_buy", 0)),
        )
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_loan_recall(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = recall_loaned_player(db, STATE.user_club_id(), int(body["player_id"]))
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_loan_buy_option(request: Request):
    db = STATE.require_db()
    body = await request.json()
    try:
        res = exercise_loan_buy_option(db, STATE.user_club_id(), int(body["player_id"]))
        res["state"] = _build_game_state(db)
        return JSONResponse(res)
    except ValueError as exc:
        return _error(str(exc))


async def api_data_hub(request: Request):
    db = STATE.require_db()
    season = int(db.get_meta("season_year", "1908") or "1908")
    return JSONResponse(get_data_hub_analytics(db, STATE.user_club_id(), season))


async def api_import_csv(request: Request):
    db = STATE.require_db()
    body = await request.json()
    origin_pack = (body.get("origin_pack") or "real_import").strip()
    try:
        if body.get("csv_text"):
            with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as tmp:
                tmp.write(body["csv_text"])
                tmp_path = tmp.name
            return JSONResponse({"ok": True, **import_players_from_csv(db, tmp_path, origin_pack=origin_pack)})
        if body.get("csv_path"):
            return JSONResponse({"ok": True, **import_players_from_csv(db, body["csv_path"], origin_pack=origin_pack)})
        return _error("Provide csv_text or csv_path")
    except Exception as exc:
        return _error(str(exc))


routes = [
    Route("/", index_page),
    Route("/api/meta/constants", api_constants),
    Route("/api/saves", api_list_saves),
    Route("/api/game/new", api_new_game, methods=["POST"]),
    Route("/api/game/load", api_load_game, methods=["POST"]),
    Route("/api/game/state", api_game_state),
    Route("/api/game/settings", api_update_settings, methods=["POST"]),
    Route("/api/world/continue", api_continue, methods=["POST"]),
    Route("/api/inbox", api_inbox),
    Route("/api/inbox/{msg_id:int}/read", api_inbox_read, methods=["POST"]),
    Route("/api/club/{club_id:int}/profile", api_club_profile),
    Route("/api/club/{club_id:int}/squad", api_club_squad),
    Route("/api/players/{player_id:int}", api_player_detail),
    Route("/api/players/{player_id:int}/move", api_player_move, methods=["POST"]),
    Route("/api/players/{player_id:int}/training", api_player_training, methods=["POST"]),
    Route("/api/players/{player_id:int}/release", api_player_release, methods=["POST"]),
    Route("/api/players/{player_id:int}/offer-clubs", api_player_offer_clubs, methods=["POST"]),
    Route("/api/players/{player_id:int}/renew", api_player_renew, methods=["POST"]),
    Route("/api/loans/in", api_loan_in, methods=["POST"]),
    Route("/api/loans/offer-out", api_loan_offer_out, methods=["POST"]),
    Route("/api/loans/accept-out", api_loan_accept_out, methods=["POST"]),
    Route("/api/loans/recall", api_loan_recall, methods=["POST"]),
    Route("/api/loans/buy-option", api_loan_buy_option, methods=["POST"]),
    Route("/api/delegation", api_get_delegation, methods=["GET"]),
    Route("/api/delegation", api_update_delegation, methods=["POST"]),
    Route("/api/scouting/dispatch", api_scout_dispatch, methods=["POST"]),
    Route("/api/scouting/assignments", api_scout_assignments),
    Route("/api/scouting/search", api_scouting_search),
    Route("/api/union/resolve", api_union_resolve, methods=["POST"]),
    Route("/api/club/team-talk", api_team_talk, methods=["POST"]),
    Route("/api/tactics", api_get_tactics, methods=["GET"]),
    Route("/api/tactics", api_save_tactics, methods=["POST"]),
    Route("/api/tactics/auto-pick", api_autopick_tactics, methods=["POST"]),
    Route("/api/tactics/fit-ranking", api_tactics_fit_ranking, methods=["POST"]),
    Route("/api/match/start", api_match_start, methods=["POST"]),
    Route("/api/match/step", api_match_step, methods=["POST"]),
    Route("/api/match/instant", api_match_instant, methods=["POST"]),
    Route("/api/match/shout", api_match_shout, methods=["POST"]),
    Route("/api/match/tactic", api_match_tactic, methods=["POST"]),
    Route("/api/match/sub", api_match_sub, methods=["POST"]),
    Route("/api/match/swap-positions", api_match_swap_positions, methods=["POST"]),
    Route("/api/match/player-role", api_match_player_role, methods=["POST"]),
    Route("/api/competitions", api_competitions),
    Route("/api/competitions/{comp_id:int}/table", api_comp_table),
    Route("/api/negotiations", api_neg_list),
    Route("/api/negotiations/start", api_neg_start, methods=["POST"]),
    Route("/api/negotiations/{neg_id:int}/counter", api_neg_counter, methods=["POST"]),
    Route("/api/negotiations/{neg_id:int}/walkaway", api_neg_walkaway, methods=["POST"]),
    Route("/api/interviews", api_interviews_list),
    Route("/api/interviews/{iv_id:int}/answer", api_interview_answer, methods=["POST"]),
    Route("/api/data-hub", api_data_hub),
    Route("/api/database/import-csv", api_import_csv, methods=["POST"]),
    Mount("/static", app=StaticFiles(directory=str(FRONTEND_DIR)), name="static"),
]

async def _global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    traceback.print_exc()
    return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


app = Starlette(debug=False, routes=routes, exception_handlers={Exception: _global_exception_handler})
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
