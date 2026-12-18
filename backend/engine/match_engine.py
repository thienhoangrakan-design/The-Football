"""Real-time 2D Match Engine: Utility Agent AI, Fair Real-Time & Long-Term Tactical Adaptation, Temp Lineups, Live Swaps & Injuries."""
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from typing import Any

from backend.constants import (
    FORMATIONS,
    INJURY_CATALOG,
    TACTICAL_PRESETS,
    UNIQUE_SKILLS_EFFECTS,
    WEATHER_CONDITIONS,
)
from backend.db.database import Database
from backend.generators.world_gen import auto_pick_club_lineup
from backend.systems.tactics_fit import calculate_role_suitability, update_player_form_after_match

ROLE_X_OFFSET = {
    "Goalkeeper": 0.0, "Sweeper Keeper": 0.035,
    "Central Defender": 0.0, "Ball-Playing Defender": 0.02, "No-Nonsense Centre-Back": -0.02, "Libero": 0.05,
    "Full-Back": 0.03, "Wing-Back": 0.07, "Complete Wing-Back": 0.10, "Inverted Wing-Back": 0.05,
    "Anchor Man": -0.03, "Half-Back": -0.04, "Defensive Midfielder": 0.0, "Deep-Lying Playmaker": 0.01,
    "Ball-Winning Midfielder": 0.03, "Regista": 0.03,
    "Central Midfielder": 0.02, "Box-to-Box Midfielder": 0.06, "Mezzala": 0.07, "Carrilero": 0.03, "Advanced Playmaker": 0.06,
    "Winger": 0.06, "Wide Midfielder": 0.02, "Inverted Winger": 0.07, "Inside Forward": 0.09, "Raumdeuter": 0.10,
    "Attacking Midfielder": 0.06, "Shadow Striker": 0.10, "Trequartista": 0.05, "Enganche": 0.03,
    "Advanced Forward": 0.08, "Poacher": 0.09, "Pressing Forward": 0.07,
    "Complete Forward": 0.06, "Deep-Lying Forward": -0.03, "Target Forward": 0.04, "False Nine": -0.06,
}

DUTY_X_OFFSET = {"Defend": -0.04, "Cover": -0.05, "Stopper": 0.02, "Support": 0.01, "Attack": 0.06}

MENTALITY_MOD = {
    "Very Defensive": -0.10, "Defensive": -0.06, "Cautious": -0.03,
    "Balanced": 0.0, "Positive": 0.04, "Attacking": 0.08, "Very Attacking": 0.12,
}


def clampf(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def display_player_name(row: dict[str, Any], name_mode: str) -> tuple[str, str]:
    if name_mode == "procedural" and row.get("alt_first_name"):
        return f"{row['alt_first_name']} {row['alt_last_name']}", row["alt_last_name"]
    return f"{row['first_name']} {row['last_name']}", row["last_name"]


@dataclass
class SimPlayer:
    id: int
    name: str
    short_name: str
    shirt_num: int
    side: str
    slot: int
    pos: str
    role: str
    duty: str
    base_x: float
    base_y: float
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    ca: int = 120
    pa: int = 140
    morale: float = 75.0
    fitness: float = 95.0
    sharpness: float = 85.0
    form_score: int = 68
    team_chemistry: int = 76
    role_fit_score: int = 75
    match_mult: float = 1.0  # Combined Form + Chemistry + Tactical Fit multiplier
    attrs: dict[str, int] = field(default_factory=dict)
    traits: list[str] = field(default_factory=list)
    unique_skills: list[str] = field(default_factory=list)
    # Mental lapse timer for low-concentration defenders
    lapse_ticks: int = 0
    lapse_dx: float = 0.0
    lapse_dy: float = 0.0
    # Match stats
    goals: int = 0
    assists: int = 0
    shots: int = 0
    shots_on_target: int = 0
    xg: float = 0.0
    yellow: int = 0
    red: int = 0
    sent_off: bool = False
    injured_in_match: dict[str, Any] | None = None
    rating: float = 6.6
    minutes_played: int = 0
    subbed_off: bool = False

    def attr100(self, key: str, default: int = 50) -> float:
        """Effective 1-100 rating scaled by Fatigue, Morale, Form, Chemistry, Role Fit & Unique Skills."""
        base = float(self.attrs.get(key, default))
        for sk in self.unique_skills:
            eff = UNIQUE_SKILLS_EFFECTS.get(sk, {})
            if key == "vision" and "vision_bonus" in eff:
                base = min(100.0, base + eff["vision_bonus"])
            if key == "first_touch" and "first_touch_bonus" in eff:
                base = min(100.0, base + eff["first_touch_bonus"])
        fatigue_mult = 0.68 + 0.32 * (self.fitness / 100.0)
        sharp_mult = 0.90 + 0.10 * (self.sharpness / 100.0)
        morale_mult = 0.92 + 0.16 * (self.morale / 100.0)
        return base * fatigue_mult * sharp_mult * morale_mult * self.match_mult

    def skill_bonus(self, key: str) -> float:
        return sum(float(UNIQUE_SKILLS_EFFECTS.get(sk, {}).get(key, 0.0)) for sk in self.unique_skills)

    def has_trait(self, trait: str) -> bool:
        return trait in self.traits


def _load_team_sim_players(
    db: Database,
    club_id: int,
    side: str,
    name_mode: str,
    temp_tactic: dict[str, Any] | None = None,
    is_ai_club: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], list[SimPlayer], list[dict[str, Any]]]:
    club = db.query_one(
        "SELECT c.*, n.code AS nation_code FROM clubs c JOIN nations n ON c.nation_id = n.id WHERE c.id = ?",
        (club_id,),
    )
    if not club:
        raise ValueError(f"Club {club_id} not found")

    if temp_tactic and temp_tactic.get("slots"):
        # Use user's temporary matchday selection WITHOUT overwriting clubs.tactic_json!
        tactic = json.loads(json.dumps(temp_tactic))
    elif is_ai_club:
        # AI automatically rotates fatigued starters before every match!
        tactic = auto_pick_club_lineup(db, club_id, rotate_tired=True, save_to_db=False)
    else:
        tactic = json.loads(club["tactic_json"]) if club["tactic_json"] else {}
        if not tactic or not tactic.get("slots") or any(s.get("player_id") is None for s in tactic["slots"]):
            tactic = auto_pick_club_lineup(db, club_id, rotate_tired=False, save_to_db=True)
            db.conn.commit()

    formation_name = tactic.get("formation", "2-3-5 Pyramid (1908)")
    form_coords = FORMATIONS.get(formation_name, FORMATIONS["4-2-3-1"])

    slot_pids = [s["player_id"] for s in tactic["slots"] if s.get("player_id")]
    bench_ids = [pid for pid in tactic.get("bench_ids", []) if pid and pid not in slot_pids]
    all_ids = slot_pids + bench_ids
    placeholders = ",".join(["?"] * len(all_ids)) if all_ids else "0"
    rows = db.query_all(f"SELECT * FROM players WHERE id IN ({placeholders})", all_ids) if all_ids else []
    by_id = {r["id"]: r for r in rows}

    if len(by_id) < 11 or any(
        by_id.get(pid, {}).get("on_strike", 0) > 0 or by_id.get(pid, {}).get("injury_days", 0) > 0
        for pid in slot_pids
    ):
        tactic = auto_pick_club_lineup(db, club_id, rotate_tired=is_ai_club, save_to_db=False)
        slot_pids = [s["player_id"] for s in tactic["slots"] if s.get("player_id")]
        bench_ids = [pid for pid in tactic.get("bench_ids", []) if pid and pid not in slot_pids]
        all_ids = slot_pids + bench_ids
        placeholders = ",".join(["?"] * len(all_ids))
        rows = db.query_all(f"SELECT * FROM players WHERE id IN ({placeholders})", all_ids)
        by_id = {r["id"]: r for r in rows}

    sim_players: list[SimPlayer] = []
    for idx, slot in enumerate(tactic["slots"]):
        p = by_id.get(slot["player_id"])
        if not p:
            continue
        fc = form_coords[idx] if idx < len(form_coords) else {"x": 0.5, "y": 0.5}
        bx, by = fc["x"], fc["y"]
        px = bx * 0.48 if side == "home" else 1.0 - (bx * 0.48)
        py = by if side == "home" else 1.0 - by
        full_n, short_n = display_player_name(p, name_mode)
        role = slot.get("role", "Central Midfielder")
        duty = slot.get("duty", "Support")
        suit = calculate_role_suitability(p, slot["pos"], role, duty)

        sim_players.append(
            SimPlayer(
                id=p["id"], name=full_n, short_name=short_n, shirt_num=idx + 1,
                side=side, slot=idx, pos=slot["pos"], role=role, duty=duty,
                base_x=bx, base_y=by, x=px, y=py,
                ca=p["ca"], pa=p["pa"], morale=float(p["morale"]), fitness=float(p["fitness"]),
                sharpness=float(p.get("sharpness", 85)),
                form_score=int(p.get("form_score", 68)),
                team_chemistry=int(p.get("team_chemistry", 76)),
                role_fit_score=suit["fit_score"],
                match_mult=suit["match_mult"],
                attrs={k: int(p[k]) for k in p.keys() if isinstance(p[k], int)},
                traits=json.loads(p.get("traits_json") or "[]"),
                unique_skills=json.loads(p.get("unique_skills_json") or "[]"),
            )
        )

    bench = [
        by_id[pid] for pid in bench_ids
        if pid in by_id and by_id[pid].get("on_strike", 0) == 0 and by_id[pid].get("injury_days", 0) == 0
    ]
    return club, tactic, sim_players, bench


def roll_match_weather(nation_code: str, rng: random.Random) -> dict[str, Any]:
    weights = []
    for w in WEATHER_CONDITIONS:
        wt = w["weight"]
        if nation_code == "ENG" and w["id"] in ("drizzle", "muddy_rain", "fog"):
            wt = int(wt * 1.65)
        elif nation_code in ("ESP", "ITA") and w["id"] == "dry":
            wt = int(wt * 1.45)
        weights.append(wt)
    return rng.choices(WEATHER_CONDITIONS, weights=weights, k=1)[0]


def calculate_xg(
    dist_to_goal: float, angle_rad: float, defender_pressure: float, is_header: bool = False, first_time: bool = False
) -> float:
    meters = max(2.0, dist_to_goal * 105.0)
    z = 1.15 - 0.135 * meters + 1.45 * angle_rad - 0.65 * defender_pressure
    if is_header:
        z -= 0.45
    if first_time:
        z += 0.14
    xg = 1.0 / (1.0 + math.exp(-z))
    return round(clampf(xg, 0.015, 0.82), 3)


class LiveMatchEngine:
    """Fair Utility-AI 2D Match Engine (ZERO rubber-banding, ZERO hidden 90th-min buffs)."""

    TICKS_PER_MINUTE = 4
    TOTAL_MINUTES = 90

    def __init__(
        self,
        db: Database,
        fixture_id: int,
        seed: int | None = None,
        user_club_id: int | None = None,
        temp_user_tactic: dict[str, Any] | None = None,
    ):
        self.db = db
        self.fixture_id = fixture_id
        self.user_club_id = user_club_id or int(db.get_meta("user_club_id", "0") or "0")
        self.name_mode = db.get_meta("name_mode", "historical") or "historical"
        self.fixture = db.query_one(
            """
            SELECT f.*, c.name AS comp_name, c.short_name AS comp_short, c.comp_type
            FROM fixtures f JOIN competitions c ON f.competition_id = c.id
            WHERE f.id = ?
            """,
            (fixture_id,),
        )
        if not self.fixture:
            raise ValueError(f"Fixture {fixture_id} not found")

        self.rng = random.Random(seed if seed is not None else (fixture_id * 9973 + random.randint(1, 999)))
        h_is_user = self.fixture["home_club_id"] == self.user_club_id
        a_is_user = self.fixture["away_club_id"] == self.user_club_id

        self.home_club, self.home_tactic, self.home_players, self.home_bench = _load_team_sim_players(
            db, self.fixture["home_club_id"], "home", self.name_mode,
            temp_tactic=(temp_user_tactic if h_is_user else None),
            is_ai_club=(not h_is_user),
        )
        self.away_club, self.away_tactic, self.away_players, self.away_bench = _load_team_sim_players(
            db, self.fixture["away_club_id"], "away", self.name_mode,
            temp_tactic=(temp_user_tactic if a_is_user else None),
            is_ai_club=(not a_is_user),
        )
        self.weather = roll_match_weather(self.home_club.get("nation_code", "ENG"), self.rng)

        self.tick = 0
        self.minute = 0
        self.finished = False
        self.committed = False
        self.half_time_paused = False

        self.ball_x, self.ball_y, self.ball_z = 0.5, 0.5, 0.0
        self.ball_vx, self.ball_vy = 0.0, 0.0
        self.ball_owner: SimPlayer | None = self.home_players[-1] if self.home_players else None
        self.last_passer: SimPlayer | None = None
        self.possession_side = "home"
        self.ball_travel_ticks = 0
        self.ball_target_player: SimPlayer | None = None

        self.home_goals = 0
        self.away_goals = 0
        self.home_xg = 0.0
        self.away_xg = 0.0
        self.home_shots = 0
        self.away_shots = 0
        self.home_sot = 0
        self.away_sot = 0
        self.home_poss_ticks = 1
        self.away_poss_ticks = 1
        self.home_subs_used = 0
        self.away_subs_used = 0
        self.home_shout_boost = 0.0
        self.away_shout_boost = 0.0
        self.subbed_off_players: list[SimPlayer] = []

        # Observable pitch telemetry for fair AI tactical adaptation (no input reading!)
        self.attack_zones = {"home": {"left": 0, "center": 0, "right": 0}, "away": {"left": 0, "center": 0, "right": 0}}
        self.marked_player_id: dict[str, int | None] = {"home": None, "away": None}
        self.ai_last_adapt_min = 0

        for team in (self.home_players, self.away_players):
            aura = sum(p.skill_bonus("morale_aura") for p in team)
            if aura > 0:
                for p in team:
                    p.morale = clampf(p.morale + aura, 20.0, 100.0)

        self.events: list[dict[str, Any]] = []
        self.commentary: list[dict[str, Any]] = [
            {
                "minute": 0, "type": "info",
                "text": (
                    f"Kick-off at {self.home_club['stadium_name']}! {self.home_club['name']} host {self.away_club['name']} "
                    f"in {self.fixture['comp_name']}. Conditions: {self.weather['label']}."
                ),
            }
        ]
        self._apply_long_term_counter_tactics()
        self._reset_kickoff("home")

    def _apply_long_term_counter_tactics(self) -> None:
        """Long-term AI Counter-Tactics ('Bắt bài'): strong AI opponents study a user's long unbeaten run."""
        ctx = json.loads(self.db.get_meta("manager_context_json", "{}") or "{}")
        streak = int(ctx.get("same_formation_unbeaten", 0))
        if streak < 5:
            return
        user_side = "home" if self.home_club["id"] == self.user_club_id else ("away" if self.away_club["id"] == self.user_club_id else None)
        if not user_side:
            return
        ai_side = "away" if user_side == "home" else "home"
        ai_club = self.away_club if ai_side == "away" else self.home_club
        if ai_club["reputation"] < 162:
            return

        user_tactic = self._get_tactic(user_side)
        ai_tactic = self._get_tactic(ai_side)
        user_team = self._get_team(user_side)

        # Pick user's highest vision/CA outfield playmaker to mark tightly
        creators = [p for p in user_team if p.pos != "GK"]
        if creators:
            key_man = max(creators, key=lambda p: p.attrs.get("vision", 50) + p.attrs.get("finishing", 50))
            self.marked_player_id[ai_side] = key_man.id

        # Fair tactical counter: if user plays high defensive line + aggressive press, AI sets Fluid Counter-Attack
        if user_tactic.get("defensive_line", 3) >= 4:
            ai_tactic["preset"] = "Fluid Counter-Attack"
            ai_tactic.update({k: v for k, v in TACTICAL_PRESETS["Fluid Counter-Attack"].items() if k != "description"})
            note = f"Pre-Match Scouting: {ai_club['name']} studied your {streak}-match unbeaten formation and set a Counter-Attack trap while tightly marking {key_man.name}!"
        else:
            ai_tactic["pressing_intensity"] = min(5, ai_tactic.get("pressing_intensity", 3) + 1)
            note = f"Pre-Match Scouting: {ai_club['name']} prepared specific counter-tactics against your {streak}-match unbeaten system, closely marking {key_man.name}."
        self.commentary.append({"minute": 0, "type": "tactic", "text": note})

    def _ai_real_time_adaptation(self) -> None:
        """Real-time fair AI adaptation reading ONLY observable match state (score, red cards, wing overloads, fatigue)."""
        if self.minute - self.ai_last_adapt_min < 12 or self.minute < 15:
            return
        self.ai_last_adapt_min = self.minute

        for side in ("home", "away"):
            cid = self._club_id(side)
            if cid == self.user_club_id:
                continue
            opp_side = "away" if side == "home" else "home"
            team = self._get_team(side)
            tactic = self._get_tactic(side)
            club_name = self.home_club["name"] if side == "home" else self.away_club["name"]
            diff = (self.home_goals - self.away_goals) if side == "home" else (self.away_goals - self.home_goals)
            sent_off_cnt = sum(1 for p in team if p.sent_off)

            # 1. Red card tactical adjustment — drop into compact block
            if sent_off_cnt > 0 and tactic.get("mentality") not in ("Defensive", "Cautious"):
                tactic["mentality"] = "Cautious"
                tactic["defensive_line"] = max(1, tactic.get("defensive_line", 3) - 1)
                self.commentary.append({
                    "minute": self.minute, "type": "tactic",
                    "text": f"AI Tactical Shift: Down to {11 - sent_off_cnt} men, {club_name} drop into a compact Cautious block.",
                })
            # 2. Protect lead late in match (minute >= 72)
            elif self.minute >= 72 and diff == 1 and tactic.get("mentality") not in ("Defensive", "Cautious"):
                tactic["mentality"] = "Cautious"
                tactic["defensive_line"] = max(2, tactic.get("defensive_line", 3) - 1)
                self.commentary.append({
                    "minute": self.minute, "type": "tactic",
                    "text": f"AI Tactical Shift: {club_name} tighten up defensively to protect their narrow lead.",
                })
            # 3. Chase equalizer when trailing after 64'
            elif self.minute >= 64 and diff < 0 and tactic.get("mentality") not in ("Attacking", "Very Attacking"):
                tactic["mentality"] = "Attacking"
                tactic["pressing_intensity"] = min(5, tactic.get("pressing_intensity", 3) + 1)
                tactic["tempo"] = min(5, tactic.get("tempo", 3) + 1)
                self.commentary.append({
                    "minute": self.minute, "type": "tactic",
                    "text": f"AI Tactical Shift: Trailing, {club_name} push men forward into an Attacking shape!",
                })
            # 4. Wing overload counter (opponent hammering left/right flanks)
            else:
                oz = self.attack_zones[opp_side]
                if oz["left"] + oz["right"] >= 14 and max(oz["left"], oz["right"]) > oz["center"] * 1.4:
                    if tactic.get("width", 3) < 4:
                        tactic["width"] = 4
                        self.commentary.append({
                            "minute": self.minute, "type": "tactic",
                            "text": f"AI Tactical Shift: {club_name} widen their shape to shut down relentless flank attacks.",
                        })
                        oz["left"] = oz["right"] = 0

            # 5. Smart AI Substitutions for tired players after 58'
            subs_used = self.home_subs_used if side == "home" else self.away_subs_used
            bench = self.home_bench if side == "home" else self.away_bench
            if self.minute >= 58 and subs_used < 4 and bench:
                tired = [p for p in team if not p.sent_off and p.pos != "GK" and p.fitness < 70]
                if tired:
                    out_p = min(tired, key=lambda p: p.fitness)
                    best_sub = max(bench, key=lambda b: calculate_role_suitability(b, out_p.pos, out_p.role, out_p.duty)["fit_score"])
                    try:
                        self.make_substitution(side, out_p.id, best_sub["id"])
                    except ValueError:
                        pass

    def _reset_kickoff(self, side: str) -> None:
        self.ball_x, self.ball_y, self.ball_z = 0.5, 0.5, 0.0
        self.ball_travel_ticks = 0
        self.ball_target_player = None
        self.last_passer = None
        self.possession_side = side
        for p in self.home_players:
            if not p.sent_off:
                p.x, p.y = clampf(p.base_x * 0.52, 0.04, 0.48), p.base_y
        for p in self.away_players:
            if not p.sent_off:
                p.x, p.y = clampf(1.0 - p.base_x * 0.52, 0.52, 0.96), 1.0 - p.base_y
        active = [p for p in self._get_team(side) if not p.sent_off]
        if active:
            taker = active[-1]
            taker.x, taker.y = (0.49 if side == "home" else 0.51), 0.50
            self.ball_owner = taker

    def _get_tactic(self, side: str) -> dict[str, Any]:
        return self.home_tactic if side == "home" else self.away_tactic

    def _get_team(self, side: str) -> list[SimPlayer]:
        return self.home_players if side == "home" else self.away_players

    def _get_active_team(self, side: str) -> list[SimPlayer]:
        return [p for p in self._get_team(side) if not p.sent_off]

    def _get_opp(self, side: str) -> list[SimPlayer]:
        return [p for p in (self.away_players if side == "home" else self.home_players) if not p.sent_off]

    def _club_id(self, side: str) -> int:
        return self.home_club["id"] if side == "home" else self.away_club["id"]

    def apply_shout(self, side: str, shout_id: str) -> str:
        team = self._get_active_team(side)
        diff = (self.home_goals - self.away_goals) if side == "home" else (self.away_goals - self.home_goals)
        delta_morale, boost = 3.0, 0.05
        if shout_id == "encourage":
            delta_morale, boost = (5.0 if diff <= 0 else 2.0), 0.05
        elif shout_id == "demand_more":
            delta_morale, boost = (4.0 if diff <= 0 else -1.5), 0.08
        elif shout_id == "praise":
            delta_morale, boost = (6.0 if diff > 0 else -2.0), (0.04 if diff > 0 else -0.02)
        elif shout_id == "fire_up":
            delta_morale, boost = 4.5, 0.09
        elif shout_id == "calm_down":
            delta_morale, boost = 3.0, 0.04
        elif shout_id == "concentrate":
            delta_morale, boost = 3.0, 0.06
        for p in team:
            p.morale = clampf(p.morale + delta_morale, 25.0, 100.0)
        if side == "home":
            self.home_shout_boost = clampf(self.home_shout_boost + boost, -0.05, 0.14)
        else:
            self.away_shout_boost = clampf(self.away_shout_boost + boost, -0.05, 0.14)
        label = shout_id.replace("_", " ").title()
        club_name = self.home_club["name"] if side == "home" else self.away_club["name"]
        msg = f"Touchline Shout ({club_name}): '{label}'"
        self.commentary.append({"minute": self.minute, "type": "shout", "text": msg})
        return msg

    def update_live_tactic(self, side: str, updates: dict[str, Any]) -> dict[str, Any]:
        tactic = self._get_tactic(side)
        if "preset" in updates and updates["preset"] in TACTICAL_PRESETS:
            tactic["preset"] = updates["preset"]
            tactic.update({k: v for k, v in TACTICAL_PRESETS[updates["preset"]].items() if k != "description"})
        for k in (
            "mentality", "tempo", "passing_directness", "pressing_intensity",
            "defensive_line", "width", "counter_press", "counter_attack",
            "work_ball_into_box", "play_out_of_defence",
        ):
            if k in updates:
                tactic[k] = updates[k]
        club_name = self.home_club["name"] if side == "home" else self.away_club["name"]
        self.commentary.append({
            "minute": self.minute, "type": "tactic",
            "text": f"Tactical change ({club_name}): {tactic.get('preset', 'Custom')} ({tactic.get('mentality', 'Balanced')}).",
        })
        return tactic

    def swap_pitch_positions(self, side: str, player_a_id: int, player_b_id: int) -> dict[str, Any]:
        """Swap two on-pitch players' tactical slots, roles & duties live mid-match!"""
        team = self._get_team(side)
        pa = next((p for p in team if p.id == player_a_id and not p.sent_off), None)
        pb = next((p for p in team if p.id == player_b_id and not p.sent_off), None)
        if not pa or not pb or pa.id == pb.id:
            raise ValueError("Select two different active on-pitch players to swap.")
        pa.slot, pb.slot = pb.slot, pa.slot
        pa.pos, pb.pos = pb.pos, pa.pos
        pa.role, pb.role = pb.role, pa.role
        pa.duty, pb.duty = pb.duty, pa.duty
        pa.base_x, pb.base_x = pb.base_x, pa.base_x
        pa.base_y, pb.base_y = pb.base_y, pa.base_y
        # Recompute role suitability for swapped positions!
        for pl in (pa, pb):
            suit = calculate_role_suitability(
                {**pl.attrs, "primary_position": pl.pos, "form_score": pl.form_score, "team_chemistry": pl.team_chemistry},
                pl.pos, pl.role, pl.duty,
            )
            pl.role_fit_score, pl.match_mult = suit["fit_score"], suit["match_mult"]
        msg = f"Positional Switch: {pa.name} ({pa.pos}) & {pb.name} ({pb.pos}) trade places!"
        self.commentary.append({"minute": self.minute, "type": "tactic", "text": msg})
        return {"message": msg}

    def update_player_role(self, side: str, player_id: int, role: str, duty: str) -> dict[str, Any]:
        team = self._get_team(side)
        p = next((x for x in team if x.id == player_id and not x.sent_off), None)
        if not p:
            raise ValueError("Active player not found.")
        p.role, p.duty = role, duty
        msg = f"Instruction: {p.name} switches to {role} ({duty})."
        self.commentary.append({"minute": self.minute, "type": "tactic", "text": msg})
        return {"message": msg}

    def make_substitution(
        self, side: str, out_player_id: int, in_player_id: int, role: str | None = None, duty: str | None = None
    ) -> dict[str, Any]:
        subs_used = self.home_subs_used if side == "home" else self.away_subs_used
        if subs_used >= 5:
            raise ValueError("Maximum 5 substitutions already used.")
        team = self._get_team(side)
        bench = self.home_bench if side == "home" else self.away_bench
        out_idx = next((i for i, p in enumerate(team) if p.id == out_player_id and not p.sent_off), None)
        in_idx = next((i for i, b in enumerate(bench) if b["id"] == in_player_id), None)
        if out_idx is None or in_idx is None:
            raise ValueError("Invalid substitution player IDs.")

        out_p = team[out_idx]
        in_row = bench.pop(in_idx)
        out_p.subbed_off = True
        self.subbed_off_players.append(out_p)

        new_role = role or out_p.role
        new_duty = duty or out_p.duty
        suit = calculate_role_suitability(in_row, out_p.pos, new_role, new_duty)
        full_n, short_n = display_player_name(in_row, self.name_mode)
        new_p = SimPlayer(
            id=in_row["id"], name=full_n, short_name=short_n, shirt_num=12 + subs_used,
            side=side, slot=out_p.slot, pos=out_p.pos, role=new_role, duty=new_duty,
            base_x=out_p.base_x, base_y=out_p.base_y, x=out_p.x, y=out_p.y,
            ca=in_row["ca"], pa=in_row["pa"], morale=float(in_row["morale"]), fitness=float(in_row["fitness"]),
            sharpness=float(in_row.get("sharpness", 85)),
            form_score=int(in_row.get("form_score", 68)),
            team_chemistry=int(in_row.get("team_chemistry", 76)),
            role_fit_score=suit["fit_score"], match_mult=suit["match_mult"],
            attrs={k: int(in_row[k]) for k in in_row.keys() if isinstance(in_row[k], int)},
            traits=json.loads(in_row.get("traits_json") or "[]"),
            unique_skills=json.loads(in_row.get("unique_skills_json") or "[]"),
        )
        team[out_idx] = new_p
        if self.ball_owner and self.ball_owner.id == out_p.id:
            self.ball_owner = new_p
        if side == "home":
            self.home_subs_used += 1
        else:
            self.away_subs_used += 1

        desc = f"Substitution: {new_p.name} ({new_role} - {new_duty}, Fit {suit['fit_score']}%) replaces {out_p.name}."
        self.events.append({
            "minute": self.minute, "event_type": "sub", "club_id": self._club_id(side),
            "player_id": new_p.id, "assist_player_id": out_p.id,
            "x": 0.5, "y": 0.0, "xg": 0.0, "outcome": "sub", "description": desc,
        })
        self.commentary.append({"minute": self.minute, "type": "sub", "text": desc})
        return {"out": out_p.name, "in": new_p.name, "subs_used": subs_used + 1}

    def _trigger_possible_injury(self, p: SimPlayer) -> None:
        """Realistic injury risk driven by fatigue, muddy 1908 pitches & low sharpness (never arbitrary)."""
        if p.pos == "GK" or p.injured_in_match:
            return
        mud_factor = 1.6 if self.weather["id"] in ("muddy_rain", "drizzle") else 1.0
        fatigue_factor = 2.4 if p.fitness < 65 else (1.3 if p.fitness < 78 else 0.7)
        sharp_factor = 1.6 if p.sharpness < 60 else 1.0
        prob = 0.00018 * mud_factor * fatigue_factor * sharp_factor
        if self.rng.random() >= prob:
            return
        inj = self.rng.choice(INJURY_CATALOG)
        days = self.rng.randint(inj["min_days"], inj["max_days"])
        p.injured_in_match = {**inj, "days": days}
        p.fitness = max(25.0, p.fitness - 25.0)
        desc = f"INJURY! {p.name} pulls up with a {inj['type']} ({inj['severity']}, est. {days} days out)!"
        self.commentary.append({"minute": self.minute, "type": "card", "text": desc})
        # Auto-sub injured player if bench available
        bench = self.home_bench if p.side == "home" else self.away_bench
        subs_used = self.home_subs_used if p.side == "home" else self.away_subs_used
        if bench and subs_used < 5:
            best_sub = max(bench, key=lambda b: calculate_role_suitability(b, p.pos, p.role, p.duty)["fit_score"])
            try:
                self.make_substitution(p.side, p.id, best_sub["id"])
            except ValueError:
                pass

    def _target_position(self, p: SimPlayer) -> tuple[float, float]:
        """Micro Agent spatial Utility positioning: finds pockets between lines & models concentration lapses."""
        tactic = self._get_tactic(p.side)
        has_ball = self.possession_side == p.side
        ment_shift = MENTALITY_MOD.get(tactic.get("mentality", "Balanced"), 0.0)
        dline_shift = (tactic.get("defensive_line", 3) - 3) * 0.03
        width_scale = 0.82 + (tactic.get("width", 3) - 1) * 0.09
        role_shift = ROLE_X_OFFSET.get(p.role, 0.0)
        duty_shift = DUTY_X_OFFSET.get(p.duty, 0.0)

        bx_local = self.ball_x if p.side == "home" else (1.0 - self.ball_x)
        by_local = self.ball_y if p.side == "home" else (1.0 - self.ball_y)

        if p.pos == "GK":
            tx = 0.05 + (0.045 if (p.role == "Sweeper Keeper" or "Pioneer Sweeper Rush" in p.unique_skills) and bx_local > 0.55 else 0.0)
            ty = clampf(0.5 + (by_local - 0.5) * 0.25, 0.36, 0.64)
        else:
            poss_shift = 0.08 if has_ball else -0.07
            tx = p.base_x + ment_shift + dline_shift + role_shift + duty_shift + poss_shift + (bx_local - 0.5) * 0.34
            y_base = 0.5 + (p.base_y - 0.5) * width_scale
            if "Inverted" in p.role or "Inside Forward" in p.role:
                y_base = 0.5 + (y_base - 0.5) * 0.72
            ty = y_base + (by_local - 0.5) * (0.22 if has_ball else 0.30)

            # High Vision / Off-the-Ball agents intelligently drift into pockets between lines when team has ball!
            if has_ball and (p.attrs.get("vision", 50) >= 76 or p.attrs.get("off_the_ball", 50) >= 78) and p.pos in ("AMC", "MC", "ST", "AML", "AMR"):
                opp_defs = [o for o in self._get_opp(p.side) if o.pos in ("DC", "DM")]
                if opp_defs:
                    avg_opp_x = sum((o.x if p.side == "home" else 1.0 - o.x) for o in opp_defs) / len(opp_defs)
                    pocket_x = clampf(avg_opp_x - 0.08, 0.45, 0.86)
                    tx = tx * 0.65 + pocket_x * 0.35

            # Mental Lapse: low-concentration defenders momentarily lose their mark even if tackling is high!
            if not has_ball and p.pos in ("DC", "DL", "DR", "DM"):
                if p.lapse_ticks > 0:
                    tx += p.lapse_dx
                    ty += p.lapse_dy
                    p.lapse_ticks -= 1
                elif p.attrs.get("concentration", 65) < 58 and self.rng.random() < 0.012:
                    p.lapse_ticks = 6
                    p.lapse_dx = self.rng.uniform(-0.07, 0.07)
                    p.lapse_dy = self.rng.uniform(-0.09, 0.09)

            # Flair-driven organic individuality (prevents robotic symmetry)
            flair_jitter = (p.attrs.get("flair", 50) / 100.0) * 0.02
            tx = clampf(tx + self.rng.uniform(-flair_jitter, flair_jitter), 0.10, 0.94)
            ty = clampf(ty + self.rng.uniform(-flair_jitter, flair_jitter), 0.06, 0.94)

        return (1.0 - tx, 1.0 - ty) if p.side == "away" else (tx, ty)

    def _move_players(self) -> None:
        all_players = self._get_active_team("home") + self._get_active_team("away")
        def_side = "away" if self.possession_side == "home" else "home"
        def_team = self._get_active_team(def_side)
        press_intensity = self._get_tactic(def_side).get("pressing_intensity", 3)

        presser: SimPlayer | None = None
        min_d = 999.0
        for dp in def_team:
            if dp.pos == "GK":
                continue
            d = math.hypot(dp.x - self.ball_x, dp.y - self.ball_y)
            if d < min_d:
                min_d, presser = d, dp

        # Tight marking target from long-term counter-tactics
        marked_id = self.marked_player_id.get(def_side)
        marked_obj = next((o for o in self._get_active_team(self.possession_side) if o.id == marked_id), None)
        marker_player = next((d for d in def_team if d.pos in ("DM", "DC", "MC") and d != presser), None)

        w_drag = float(self.weather["ball_drag"])
        w_stam = float(self.weather["stamina_mult"])

        for p in all_players:
            tx, ty = self._target_position(p)
            if self.ball_owner and p.id == self.ball_owner.id:
                goal_x = 0.97 if p.side == "home" else 0.03
                tx = p.x + (goal_x - p.x) * 0.16 + self.rng.uniform(-0.02, 0.02)
                ty = clampf(p.y + (0.5 - p.y) * 0.10 + self.rng.uniform(-0.03, 0.03), 0.07, 0.93)
            elif presser and p.id == presser.id and min_d < (0.18 + press_intensity * 0.05):
                tx, ty = self.ball_x, self.ball_y
            elif marked_obj and marker_player and p.id == marker_player.id:
                tx, ty = clampf(marked_obj.x + (-0.02 if def_side == "home" else 0.02), 0.08, 0.92), marked_obj.y
            elif self.ball_target_player and p.id == self.ball_target_player.id:
                tx, ty = self.ball_x, self.ball_y

            dx, dy = tx - p.x, ty - p.y
            dist = math.hypot(dx, dy)
            speed = (0.015 + (p.attr100("pace") + p.attr100("acceleration")) / 200.0 * 0.022 + p.skill_bonus("speed_bonus")) * (0.88 + 0.12 * w_drag)
            if dist > 0.001:
                step = min(dist, speed)
                p.vx, p.vy = (dx / dist) * step, (dy / dist) * step
                p.x, p.y = clampf(p.x + p.vx, 0.02, 0.98), clampf(p.y + p.vy, 0.03, 0.97)

            tactic = self._get_tactic(p.side)
            drain = (0.044 + tactic.get("pressing_intensity", 3) * 0.007 + tactic.get("tempo", 3) * 0.004) * w_stam
            stamina_factor = 1.28 - (p.attrs.get("stamina", 60) / 100.0) * 0.58
            p.fitness = max(28.0, p.fitness - drain * stamina_factor)
            self._trigger_possible_injury(p)

    def _resolve_shot(self, shooter: SimPlayer) -> None:
        side = shooter.side
        opp_team = self._get_opp(side)
        gk = next((p for p in opp_team if p.pos == "GK"), opp_team[0])
        goal_x = 1.0 if side == "home" else 0.0

        dx, dy = abs(goal_x - shooter.x), abs(0.5 - shooter.y)
        dist = math.hypot(dx, dy)
        angle = math.atan2(0.108 * max(0.02, dx), max(0.0004, dx * dx + dy * dy))

        nearby_defs = sum(1 for d in opp_team if d.pos != "GK" and math.hypot(d.x - shooter.x, d.y - shooter.y) < 0.065)
        pressure = min(2.0, nearby_defs * 0.55)
        first_time = (shooter.has_trait("Tries First Time Shots") or "Direct Shot" in shooter.unique_skills) and self.last_passer is not None
        xg = calculate_xg(dist, angle, pressure, is_header=(dist < 0.12 and self.ball_z > 0.3), first_time=first_time)

        fin_100 = (
            shooter.attr100("finishing") * 0.45 + shooter.attr100("composure") * 0.25
            + shooter.attr100("technique") * 0.20 + (shooter.attr100("long_shots") * 0.25 if dist > 0.20 else 0.0)
        )
        if shooter.has_trait("Places Shots") or shooter.has_trait("Curls Ball"):
            fin_100 += 6.0
        if shooter.has_trait("Shoots With Power"):
            fin_100 += 5.0

        gk_100 = gk.attr100("gk_reflexes") * 0.42 + gk.attr100("gk_handling") * 0.22 + gk.attr100("gk_one_on_ones") * 0.20 + gk.attr100("positioning") * 0.16
        shout_mod = self.home_shout_boost if side == "home" else self.away_shout_boost
        # Strictly fair: NO hidden 90th-minute buff, NO rubber-banding!
        skill_edge = ((fin_100 - gk_100) / 5.0) * 0.018 + shooter.skill_bonus("shot_bonus") - gk.skill_bonus("gk_bonus") + shout_mod * 0.35
        goal_prob = clampf(xg * (1.0 + skill_edge), 0.01, 0.85)
        on_target_prob = clampf(0.42 + (fin_100 / 5.0) * 0.018 - dist * 0.55, 0.22, 0.82)

        shooter.shots += 1
        shooter.xg += xg
        if side == "home":
            self.home_shots += 1
            self.home_xg += xg
        else:
            self.away_shots += 1
            self.away_xg += xg

        roll = self.rng.random()
        assister = self.last_passer if (self.last_passer and self.last_passer.side == side and self.last_passer.id != shooter.id) else None
        club_id = self._club_id(side)
        club_name = self.home_club["short_name"] if side == "home" else self.away_club["short_name"]
        norm_x = shooter.x if side == "home" else (1.0 - shooter.x)
        norm_y = shooter.y if side == "home" else (1.0 - shooter.y)

        if roll < goal_prob:
            shooter.goals += 1
            shooter.shots_on_target += 1
            shooter.rating = min(10.0, shooter.rating + 1.05)
            gk.rating = max(4.5, gk.rating - 0.35)
            if assister:
                assister.assists += 1
                assister.rating = min(10.0, assister.rating + 0.55)
            if side == "home":
                self.home_goals += 1
                self.home_sot += 1
            else:
                self.away_goals += 1
                self.away_sot += 1
            assist_txt = f" (Assist: {assister.name})" if assister else ""
            skill_tag = f" [{shooter.unique_skills[0]}!]" if shooter.unique_skills else ""
            desc = f"GOAL! {shooter.name} ({club_name}){skill_tag} finishes clinically!{assist_txt} [xG {xg:.2f}]"
            self.events.append({
                "minute": self.minute, "event_type": "goal", "club_id": club_id,
                "player_id": shooter.id, "assist_player_id": assister.id if assister else None,
                "x": round(norm_x, 3), "y": round(norm_y, 3), "xg": xg, "outcome": "goal", "description": desc,
            })
            self.commentary.append({"minute": self.minute, "type": "goal", "text": desc})
            self._reset_kickoff("away" if side == "home" else "home")
        elif roll < max(goal_prob + 0.08, on_target_prob):
            shooter.shots_on_target += 1
            gk.rating = min(10.0, gk.rating + 0.22)
            if side == "home":
                self.home_sot += 1
            else:
                self.away_sot += 1
            gk_tag = f" [{gk.unique_skills[0]}]" if gk.unique_skills else ""
            desc = f"SAVE! {gk.name}{gk_tag} denies {shooter.name} ({club_name}) [xG {xg:.2f}]."
            self.events.append({
                "minute": self.minute, "event_type": "shot", "club_id": club_id,
                "player_id": shooter.id, "assist_player_id": assister.id if assister else None,
                "x": round(norm_x, 3), "y": round(norm_y, 3), "xg": xg, "outcome": "saved", "description": desc,
            })
            if xg >= 0.18:
                self.commentary.append({"minute": self.minute, "type": "chance", "text": desc})
            self.ball_owner, self.possession_side, self.last_passer = gk, gk.side, None
            self.ball_x, self.ball_y = gk.x, gk.y
        else:
            desc = f"Shot off target by {shooter.name} ({club_name}) [xG {xg:.2f}]."
            self.events.append({
                "minute": self.minute, "event_type": "shot", "club_id": club_id,
                "player_id": shooter.id, "assist_player_id": assister.id if assister else None,
                "x": round(norm_x, 3), "y": round(norm_y, 3), "xg": xg, "outcome": "off_target", "description": desc,
            })
            if xg >= 0.24:
                self.commentary.append({"minute": self.minute, "type": "chance", "text": desc})
            self.ball_owner, self.possession_side, self.last_passer = gk, gk.side, None
            self.ball_x, self.ball_y = gk.x, gk.y

    def _resolve_ball_action(self) -> None:
        """Utility-AI ball carrier decision engine (Shoot vs Killer Pass vs Safe Pass vs Dribble)."""
        if self.ball_travel_ticks > 0:
            drag = float(self.weather["ball_drag"])
            self.ball_x = clampf(self.ball_x + self.ball_vx * drag, 0.02, 0.98)
            self.ball_y = clampf(self.ball_y + self.ball_vy * drag, 0.03, 0.97)
            self.ball_z = max(0.0, self.ball_z - 0.15)
            self.ball_travel_ticks -= 1
            if self.ball_travel_ticks == 0 and self.ball_target_player:
                target = self.ball_target_player
                opp = self._get_opp(target.side)
                if opp:
                    interceptor = min(opp, key=lambda d: math.hypot(d.x - self.ball_x, d.y - self.ball_y))
                    d_int = math.hypot(interceptor.x - self.ball_x, interceptor.y - self.ball_y)
                    d_tgt = math.hypot(target.x - self.ball_x, target.y - self.ball_y)
                    if d_int < d_tgt * 0.85 and d_int < 0.08:
                        int_prob = clampf(0.30 + ((interceptor.attr100("anticipation") - target.attr100("first_touch")) / 5.0) * 0.03, 0.12, 0.72)
                        if self.rng.random() < int_prob:
                            self.ball_owner, self.possession_side, self.last_passer = interceptor, interceptor.side, None
                            interceptor.rating = min(9.8, interceptor.rating + 0.06)
                            self.ball_target_player = None
                            return
                self.ball_owner, self.possession_side = target, target.side
                self.ball_x, self.ball_y = target.x, target.y
                self.ball_target_player = None
            return

        carrier = self.ball_owner
        if not carrier or carrier.sent_off:
            active_h = self._get_active_team("home")
            self.ball_owner = active_h[min(5, len(active_h) - 1)]
            carrier = self.ball_owner

        side = carrier.side
        self.possession_side = side
        self.ball_x, self.ball_y = carrier.x, carrier.y
        tactic = self._get_tactic(side)
        team = self._get_active_team(side)
        opp = self._get_opp(side)
        goal_x = 1.0 if side == "home" else 0.0
        dist_to_goal = math.hypot(goal_x - carrier.x, 0.5 - carrier.y)

        # Log attack zone telemetry for fair AI wing-overload adaptation
        if (side == "home" and carrier.x > 0.65) or (side == "away" and carrier.x < 0.35):
            zone = "left" if carrier.y < 0.30 else ("right" if carrier.y > 0.70 else "center")
            self.attack_zones[side][zone] += 1

        # 1. Tackle / Foul / Yellow & Second-Yellow Red Card
        opp_outfield = [d for d in opp if d.pos != "GK"]
        if opp_outfield and carrier.pos != "GK":
            nearest_def = min(opp_outfield, key=lambda d: math.hypot(d.x - carrier.x, d.y - carrier.y))
            if math.hypot(nearest_def.x - carrier.x, nearest_def.y - carrier.y) < 0.055:
                opp_tactic = self._get_tactic(nearest_def.side)
                press_bonus = (opp_tactic.get("pressing_intensity", 3) - 3) * 0.035
                tackle_100 = (nearest_def.attr100("tackling") + nearest_def.attr100("marking") + nearest_def.attr100("strength")) / 3.0
                evade_100 = (carrier.attr100("dribbling") + carrier.attr100("agility") + carrier.attr100("balance")) / 3.0
                win_prob = clampf(
                    0.24 + ((tackle_100 - evade_100) / 5.0) * 0.025 + press_bonus + nearest_def.skill_bonus("tackle_bonus") - carrier.skill_bonus("dribble_bonus"),
                    0.08, 0.58,
                )
                if self.rng.random() < win_prob:
                    foul_risk = 0.045 + (nearest_def.attrs.get("aggression", 55) - 55) * 0.0008
                    if self.rng.random() < foul_risk:
                        if nearest_def.yellow == 1 and self.rng.random() < 0.28:
                            nearest_def.red = 1
                            nearest_def.sent_off = True
                            nearest_def.rating = max(3.5, nearest_def.rating - 1.2)
                            desc = f"RED CARD! {nearest_def.name} receives a second yellow and is sent off!"
                            self.events.append({
                                "minute": self.minute, "event_type": "red", "club_id": self._club_id(nearest_def.side),
                                "player_id": nearest_def.id, "assist_player_id": None,
                                "x": round(carrier.x, 3), "y": round(carrier.y, 3), "xg": 0.0, "outcome": "red", "description": desc,
                            })
                            self.commentary.append({"minute": self.minute, "type": "card", "text": desc})
                        elif nearest_def.yellow == 0:
                            nearest_def.yellow = 1
                            nearest_def.rating = max(4.5, nearest_def.rating - 0.25)
                            desc = f"Yellow card: {nearest_def.name} booked for fouling {carrier.name}."
                            self.events.append({
                                "minute": self.minute, "event_type": "yellow", "club_id": self._club_id(nearest_def.side),
                                "player_id": nearest_def.id, "assist_player_id": None,
                                "x": round(carrier.x, 3), "y": round(carrier.y, 3), "xg": 0.0, "outcome": "yellow", "description": desc,
                            })
                            self.commentary.append({"minute": self.minute, "type": "card", "text": desc})
                    else:
                        self.ball_owner, self.possession_side, self.last_passer = nearest_def, nearest_def.side, None
                        nearest_def.rating = min(9.8, nearest_def.rating + 0.08)
                        return

        # 2. UTILITY AI ACTION SCORING (Shoot vs Best Pass vs Dribble)
        vision_norm = carrier.attr100("vision") / 100.0
        decisions_norm = carrier.attr100("decisions") / 100.0
        drib_norm = carrier.attr100("dribbling") / 100.0
        fin_norm = carrier.attr100("finishing") / 100.0
        long_norm = carrier.attr100("long_shots") / 100.0

        # A. Utility of Shooting
        shoot_range = (0.22 if not tactic.get("work_ball_into_box") else 0.17) + carrier.skill_bonus("range_bonus")
        if carrier.attrs.get("long_shots", 50) >= 80 or carrier.has_trait("Shoots With Power"):
            shoot_range += 0.05
        u_shoot = -1.0
        if carrier.pos != "GK" and dist_to_goal < shoot_range:
            # Smart high-decision playmakers avoid low-value potshots when better passes exist!
            u_shoot = (0.85 - dist_to_goal * 3.1) + fin_norm * 0.35 + (long_norm * 0.25 if dist_to_goal > 0.18 else 0.0)
            if tactic.get("work_ball_into_box") and dist_to_goal > 0.14:
                u_shoot -= 0.22

        # B. Utility of Passing (evaluating best candidate teammate)
        teammates = [t for t in team if t.id != carrier.id and t.pos != "GK"]
        best_t, best_pass_u = None, -1.0
        directness = tactic.get("passing_directness", 3)
        for t in teammates:
            d = math.hypot(t.x - carrier.x, t.y - carrier.y)
            forward = (t.x - carrier.x) if side == "home" else (carrier.x - t.x)
            nearest_o = min((math.hypot(o.x - t.x, o.y - t.y) for o in opp), default=0.3)
            ideal_d = 0.14 + directness * 0.06
            # High-vision midfielders strongly value penetrating killer passes to open forwards!
            killer_u = (0.36 * vision_norm) if (forward > 0.12 and nearest_o > 0.08) else 0.0
            if carrier.has_trait("Tries Killer Balls Often") and forward > 0.13:
                killer_u += 0.18
            u = 0.42 + forward * (0.85 + directness * 0.22) + nearest_o * 1.15 - abs(d - ideal_d) * 1.45 + killer_u + decisions_norm * 0.18
            if u > best_pass_u:
                best_pass_u, best_t = u, t
        if carrier.pos == "GK":
            best_pass_u += 1.2

        # C. Utility of Dribbling / Carrying
        u_dribble = 0.36 + drib_norm * 0.42 + (0.14 if carrier.has_trait("Runs With Ball Often") else 0.0) - (0.12 if tactic.get("tempo", 3) >= 4 else 0.0)

        # Add personality variance (Flair + Decisions noise) so agents feel alive, not robotic
        noise = 0.22 - decisions_norm * 0.09
        u_shoot += self.rng.uniform(-noise, noise)
        best_pass_u += self.rng.uniform(-noise, noise)
        u_dribble += self.rng.uniform(-noise, noise)

        if u_shoot >= best_pass_u and u_shoot >= u_dribble and u_shoot > 0.20:
            self._resolve_shot(carrier)
            return

        if best_t and best_pass_u >= u_dribble:
            pass_dist = math.hypot(best_t.x - carrier.x, best_t.y - carrier.y)
            pass_100 = carrier.attr100("passing") * 0.5 + carrier.attr100("vision") * 0.3 + carrier.attr100("decisions") * 0.2
            accuracy = clampf(
                0.84 + ((pass_100 - 55.0) / 5.0) * 0.015 + carrier.skill_bonus("pass_bonus") - float(self.weather["pass_penalty"]) - pass_dist * 0.32,
                0.38, 0.96,
            )
            travel = max(1, min(4, int(round(pass_dist * 10))))
            tx, ty = best_t.x, best_t.y
            if self.rng.random() > accuracy:
                tx = clampf(tx + self.rng.uniform(-0.09, 0.09), 0.03, 0.97)
                ty = clampf(ty + self.rng.uniform(-0.09, 0.09), 0.04, 0.96)
            self.last_passer = carrier
            self.ball_owner = None
            self.ball_target_player = best_t
            self.ball_travel_ticks = travel
            self.ball_vx = (tx - self.ball_x) / travel
            self.ball_vy = (ty - self.ball_y) / travel
            self.ball_z = 0.45 if pass_dist > 0.28 else 0.10
            carrier.rating = min(9.8, carrier.rating + 0.01)

    def step_tick(self) -> dict[str, Any]:
        if self.finished:
            return self.get_snapshot()
        self.tick += 1
        new_min = min(self.TOTAL_MINUTES, (self.tick + self.TICKS_PER_MINUTE - 1) // self.TICKS_PER_MINUTE)
        if new_min > self.minute:
            self.minute = new_min
            for p in self._get_active_team("home") + self._get_active_team("away"):
                p.minutes_played += 1
            self.home_shout_boost *= 0.96
            self.away_shout_boost *= 0.96
            self._ai_real_time_adaptation()
            if self.minute == 45 and not self.half_time_paused:
                self.half_time_paused = True
                self.commentary.append({
                    "minute": 45, "type": "info",
                    "text": f"Half-Time: {self.home_club['short_name']} {self.home_goals} - {self.away_goals} {self.away_club['short_name']}.",
                })
                self._reset_kickoff("away")

        self._move_players()
        self._resolve_ball_action()
        if self.possession_side == "home":
            self.home_poss_ticks += 1
        else:
            self.away_poss_ticks += 1

        if self.tick >= self.TOTAL_MINUTES * self.TICKS_PER_MINUTE:
            self.finished = True
            self.minute = 90
            self.commentary.append({
                "minute": 90, "type": "info",
                "text": f"Full-Time! {self.home_club['name']} {self.home_goals} - {self.away_goals} {self.away_club['name']}.",
            })
        return self.get_snapshot()

    def step_batch(self, ticks: int = 4) -> dict[str, Any]:
        frames: list[dict[str, Any]] = []
        for _ in range(max(1, ticks)):
            if self.finished:
                break
            self.step_tick()
            frames.append(self.get_frame())
        snap = self.get_snapshot()
        snap["frames"] = frames
        return snap

    def simulate_to_end(self) -> dict[str, Any]:
        while not self.finished:
            self.step_tick()
        return self.get_snapshot()

    def get_frame(self) -> dict[str, Any]:
        return {
            "tick": self.tick, "minute": self.minute,
            "ball": {
                "x": round(self.ball_x, 4), "y": round(self.ball_y, 4), "z": round(self.ball_z, 3),
                "owner_id": self.ball_owner.id if self.ball_owner else None,
            },
            "players": [
                {"id": p.id, "num": p.shirt_num, "name": p.short_name, "side": p.side, "x": round(p.x, 4), "y": round(p.y, 4), "fitness": round(p.fitness, 0)}
                for p in self._get_active_team("home") + self._get_active_team("away")
            ],
        }

    def get_snapshot(self) -> dict[str, Any]:
        total_poss = max(1, self.home_poss_ticks + self.away_poss_ticks)
        home_poss = round((self.home_poss_ticks / total_poss) * 100.0, 1)
        return {
            "fixture_id": self.fixture_id, "competition": self.fixture["comp_name"], "round_name": self.fixture["round_name"],
            "weather": self.weather, "minute": self.minute, "tick": self.tick,
            "finished": self.finished, "committed": self.committed,
            "home": {
                "id": self.home_club["id"], "name": self.home_club["name"], "short_name": self.home_club["short_name"],
                "primary_color": self.home_club["primary_color"], "secondary_color": self.home_club["secondary_color"],
                "goals": self.home_goals, "xg": round(self.home_xg, 2), "shots": self.home_shots,
                "shots_on_target": self.home_sot, "possession": home_poss, "subs_used": self.home_subs_used,
                "tactic": self.home_tactic,
                "lineup": [
                    {"id": p.id, "name": p.name, "pos": p.pos, "role": p.role, "duty": p.duty, "num": p.shirt_num,
                     "ca": p.ca, "pa": p.pa, "fitness": round(p.fitness), "morale": round(p.morale), "form_score": p.form_score,
                     "role_fit": p.role_fit_score, "goals": p.goals, "assists": p.assists,
                     "xg": round(p.xg, 2), "rating": round(p.rating, 1), "yellow": p.yellow, "red": p.red, "sent_off": p.sent_off}
                    for p in self.home_players
                ],
                "bench": [
                    {"id": b["id"], "name": display_player_name(b, self.name_mode)[0], "pos": b["primary_position"], "ca": b["ca"], "pa": b["pa"], "fitness": b["fitness"], "form_score": b.get("form_score", 68)}
                    for b in self.home_bench
                ],
            },
            "away": {
                "id": self.away_club["id"], "name": self.away_club["name"], "short_name": self.away_club["short_name"],
                "primary_color": self.away_club["primary_color"], "secondary_color": self.away_club["secondary_color"],
                "goals": self.away_goals, "xg": round(self.away_xg, 2), "shots": self.away_shots,
                "shots_on_target": self.away_sot, "possession": round(100.0 - home_poss, 1), "subs_used": self.away_subs_used,
                "tactic": self.away_tactic,
                "lineup": [
                    {"id": p.id, "name": p.name, "pos": p.pos, "role": p.role, "duty": p.duty, "num": p.shirt_num,
                     "ca": p.ca, "pa": p.pa, "fitness": round(p.fitness), "morale": round(p.morale), "form_score": p.form_score,
                     "role_fit": p.role_fit_score, "goals": p.goals, "assists": p.assists,
                     "xg": round(p.xg, 2), "rating": round(p.rating, 1), "yellow": p.yellow, "red": p.red, "sent_off": p.sent_off}
                    for p in self.away_players
                ],
                "bench": [
                    {"id": b["id"], "name": display_player_name(b, self.name_mode)[0], "pos": b["primary_position"], "ca": b["ca"], "pa": b["pa"], "fitness": b["fitness"], "form_score": b.get("form_score", 68)}
                    for b in self.away_bench
                ],
            },
            "frame": self.get_frame(), "events": self.events, "commentary": self.commentary[-35:],
        }

    def commit_to_db(self, user_club_id: int | None = None) -> dict[str, Any]:
        if self.committed:
            return self.get_snapshot()
        if not self.finished:
            self.simulate_to_end()

        total_poss = max(1, self.home_poss_ticks + self.away_poss_ticks)
        home_poss = round((self.home_poss_ticks / total_poss) * 100.0, 1)
        away_poss = round(100.0 - home_poss, 1)

        self.db.execute(
            """
            UPDATE fixtures
            SET played = 1, home_goals = ?, away_goals = ?, home_xg = ?, away_xg = ?,
                home_shots = ?, away_shots = ?, home_possession = ?, away_possession = ?,
                weather = ?, stats_json = ?
            WHERE id = ?
            """,
            (
                self.home_goals, self.away_goals, round(self.home_xg, 2), round(self.away_xg, 2),
                self.home_shots, self.away_shots, home_poss, away_poss, self.weather["label"],
                json.dumps({"home_sot": self.home_sot, "away_sot": self.away_sot}), self.fixture_id,
            ),
            commit=False,
        )

        if self.events:
            self.db.executemany(
                """
                INSERT INTO match_events (fixture_id, minute, event_type, club_id, player_id, assist_player_id, x, y, xg, outcome, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (self.fixture_id, e["minute"], e["event_type"], e["club_id"], e["player_id"],
                     e["assist_player_id"], e["x"], e["y"], e["xg"], e["outcome"], e["description"])
                    for e in self.events
                ],
                commit=False,
            )

        # Context-aware memory update for user club (prevents absurd morale collapses after 1 loss!)
        ucid = user_club_id or self.user_club_id
        ctx = json.loads(self.db.get_meta("manager_context_json", "{}") or "{}")
        home_win, away_win = self.home_goals > self.away_goals, self.away_goals > self.home_goals
        user_reputation_shield = (int(ctx.get("trophies_won", 0)) >= 1 or int(ctx.get("unbeaten_streak", 0)) >= 5)

        all_participants = self.home_players + self.away_players + self.subbed_off_players
        for p in all_participants:
            is_home = p.side == "home"
            conceded = self.away_goals if is_home else self.home_goals
            won = home_win if is_home else away_win
            lost = away_win if is_home else home_win
            cs = 1 if (p.pos == "GK" and conceded == 0) else 0

            # Context-aware morale: winning managers with high credit don't suffer panic morale crashes from 1 defeat!
            if won:
                morale_delta = 5
            elif lost:
                morale_delta = -1 if (self._club_id(p.side) == ucid and user_reputation_shield) else -4
            else:
                morale_delta = 1

            row = self.db.query_one("SELECT recent_ratings_json, form_score, team_chemistry, tactical_familiarity FROM players WHERE id = ?", (p.id,))
            new_r_json, new_form = update_player_form_after_match(
                row["recent_ratings_json"] if row else "[]", p.rating, row["form_score"] if row else 68
            )
            new_chem = min(100, (row["team_chemistry"] if row else 76) + (2 if won else 1))
            new_tfam = min(100, (row["tactical_familiarity"] if row else 74) + (2 if p.role_fit_score >= 70 else 0))

            # Persist any in-match injury + psychological & sharpness impact!
            inj = p.injured_in_match
            if inj:
                morale_delta -= int(inj["morale_hit"])
                new_sharp = max(25, int(round(p.sharpness - inj["sharpness_drop"])))
                new_form = max(30, new_form - 8)
                self.db.execute(
                    """
                    UPDATE players
                    SET injury_days = ?, injury_total_days = ?, injury_type = ?, injury_severity = ?,
                        rehab_phase = 'acute', sharpness = ?
                    WHERE id = ?
                    """,
                    (inj["days"], inj["days"], inj["type"], inj["severity"], new_sharp, p.id),
                    commit=False,
                )

            self.db.execute(
                """
                UPDATE players
                SET apps = apps + 1, goals = goals + ?, assists = assists + ?,
                    xg_total = xg_total + ?, shots_total = shots_total + ?,
                    shots_on_target = shots_on_target + ?, rating_sum = rating_sum + ?,
                    yellow_cards = yellow_cards + ?, red_cards = red_cards + ?,
                    minutes_played = minutes_played + ?, clean_sheets = clean_sheets + ?,
                    fitness = ?, morale = ?, form_score = ?, recent_ratings_json = ?,
                    team_chemistry = ?, tactical_familiarity = ?,
                    sharpness = MIN(100, sharpness + 4)
                WHERE id = ?
                """,
                (
                    p.goals, p.assists, round(p.xg, 3), p.shots, p.shots_on_target, round(p.rating, 2),
                    p.yellow, p.red, max(1, p.minutes_played), cs,
                    max(40, min(100, int(round(p.fitness)))),
                    max(20, min(100, int(round(p.morale + morale_delta)))),
                    new_form, new_r_json, new_chem, new_tfam, p.id,
                ),
                commit=False,
            )

        if ucid in (self.home_club["id"], self.away_club["id"]):
            is_home = ucid == self.home_club["id"]
            won = home_win if is_home else away_win
            lost = away_win if is_home else home_win
            res_char = "W" if won else ("L" if lost else "D")
            user_form = self._get_tactic("home" if is_home else "away").get("formation", "")

            ctx["total_matches"] = int(ctx.get("total_matches", 0)) + 1
            if won:
                ctx["total_wins"] = int(ctx.get("total_wins", 0)) + 1
                ctx["win_streak"] = int(ctx.get("win_streak", 0)) + 1
                ctx["unbeaten_streak"] = int(ctx.get("unbeaten_streak", 0)) + 1
                ctx["loss_streak"] = 0
            elif lost:
                ctx["win_streak"] = 0
                ctx["unbeaten_streak"] = 0
                ctx["loss_streak"] = int(ctx.get("loss_streak", 0)) + 1
            else:
                ctx["win_streak"] = 0
                ctx["unbeaten_streak"] = int(ctx.get("unbeaten_streak", 0)) + 1
                ctx["loss_streak"] = 0

            if not lost and ctx.get("last_formation") == user_form:
                ctx["same_formation_unbeaten"] = int(ctx.get("same_formation_unbeaten", 0)) + 1
            elif not lost:
                ctx["same_formation_unbeaten"] = 1
            else:
                ctx["same_formation_unbeaten"] = 0
            ctx["last_formation"] = user_form
            l10 = list(ctx.get("last_10", []))
            l10.append(res_char)
            ctx["last_10"] = l10[-10:]
            self.db.set_meta("manager_context_json", json.dumps(ctx), commit=False)

            # Context-aware Board Confidence: a proven trophy/unbeaten manager only loses -1 on a single slip
            conf_delta = 3 if won else ((-1 if user_reputation_shield else -3) if lost else 0)
            self.db.execute(
                "UPDATE clubs SET board_confidence = MAX(10, MIN(100, board_confidence + ?)) WHERE id = ?",
                (conf_delta, ucid),
                commit=False,
            )
            cur_date = self.db.get_meta("current_date", self.fixture["match_date"]) or self.fixture["match_date"]
            context_note = (
                f"Context: {ctx['unbeaten_streak']} matches unbeaten — strong rival scouts are starting to study your {user_form} shape!"
                if ctx["same_formation_unbeaten"] >= 5
                else (
                    "Board & Dressing Room Note: Despite this single setback, your strong track record keeps full confidence intact."
                    if (lost and user_reputation_shield)
                    else f"Recent form (Last 10): {''.join(ctx['last_10'])}"
                )
            )
            self.db.add_inbox(
                msg_date=cur_date,
                sender="Assistant Manager",
                subject=f"Match Report: {self.home_club['short_name']} {self.home_goals} - {self.away_goals} {self.away_club['short_name']}",
                body=(
                    f"{self.fixture['comp_name']} ({self.fixture['round_name']})\n"
                    f"Weather & Pitch: {self.weather['label']}\n"
                    f"Score: {self.home_club['name']} {self.home_goals} - {self.away_goals} {self.away_club['name']}\n"
                    f"xG: {self.home_xg:.2f} - {self.away_xg:.2f} | Shots: {self.home_shots} - {self.away_shots} | "
                    f"Possession: {home_poss}% - {away_poss}%\n\n{context_note}"
                ),
                category="match",
                related_id=self.fixture_id,
                commit=False,
            )

        self.db.conn.commit()
        self.committed = True
        return self.get_snapshot()


def quick_simulate_fixture(db: Database, fixture_id: int, user_club_id: int | None = None) -> dict[str, Any]:
    fx = db.query_one("SELECT * FROM fixtures WHERE id = ?", (fixture_id,))
    if not fx or fx["played"]:
        return {}
    if user_club_id in (fx["home_club_id"], fx["away_club_id"]):
        eng = LiveMatchEngine(db, fixture_id, user_club_id=user_club_id)
        eng.simulate_to_end()
        return eng.commit_to_db(user_club_id=user_club_id)

    rng = random.Random(fixture_id * 7919 + 17)
    home = db.query_one("SELECT id, reputation FROM clubs WHERE id = ?", (fx["home_club_id"],))
    away = db.query_one("SELECT id, reputation FROM clubs WHERE id = ?", (fx["away_club_id"],))
    if not home or not away:
        return {}

    diff = (home["reputation"] + 6.0 - float(away["reputation"])) / 35.0
    h_xg = clampf(1.38 + diff * 0.65 + rng.gauss(0, 0.35), 0.25, 3.8)
    a_xg = clampf(1.12 - diff * 0.55 + rng.gauss(0, 0.35), 0.20, 3.5)

    def poisson(lam: float) -> int:
        l_val, k, p = math.exp(-lam), 0, 1.0
        while p > l_val:
            k += 1
            p *= rng.random()
        return k - 1

    h_goals, a_goals = poisson(h_xg), poisson(a_xg)
    h_shots = max(h_goals + 2, int(round(h_xg * 7.8 + rng.randint(-2, 4))))
    a_shots = max(a_goals + 2, int(round(a_xg * 7.8 + rng.randint(-2, 4))))
    h_poss = round(clampf(50.0 + diff * 9.0 + rng.gauss(0, 5.0), 30.0, 72.0), 1)
    weather = rng.choice(WEATHER_CONDITIONS)["label"]

    db.execute(
        """
        UPDATE fixtures
        SET played = 1, home_goals = ?, away_goals = ?, home_xg = ?, away_xg = ?,
            home_shots = ?, away_shots = ?, home_possession = ?, away_possession = ?, weather = ?
        WHERE id = ?
        """,
        (h_goals, a_goals, round(h_xg, 2), round(a_xg, 2), h_shots, a_shots, h_poss, round(100.0 - h_poss, 1), weather, fixture_id),
        commit=False,
    )

    for cid, goals, xg_val in ((fx["home_club_id"], h_goals, h_xg), (fx["away_club_id"], a_goals, a_xg)):
        # AI background squad rotation: prioritize fitter available seniors!
        squad = db.query_all(
            "SELECT id, primary_position FROM players WHERE club_id = ? AND squad_status = 'senior' AND injury_days = 0 ORDER BY (ca + fitness * 0.35) DESC LIMIT 11",
            (cid,),
        )
        if not squad:
            continue
        for sp in squad:
            db.execute(
                "UPDATE players SET apps = apps + 1, minutes_played = minutes_played + 90, fitness = MAX(62, fitness - 12), rating_sum = rating_sum + ? WHERE id = ?",
                (round(rng.uniform(6.2, 7.6), 2), sp["id"]),
                commit=False,
            )
        attackers = [p for p in squad if p["primary_position"] in ("ST", "AML", "AMR", "AMC")] or squad
        creators = [p for p in squad if p["primary_position"] in ("AMC", "MC", "AML", "AMR", "DL", "DR")] or squad
        for _ in range(goals):
            scorer, assister = rng.choice(attackers), rng.choice(creators)
            db.execute(
                "UPDATE players SET goals = goals + 1, xg_total = xg_total + ?, shots_total = shots_total + 2, shots_on_target = shots_on_target + 1 WHERE id = ?",
                (round(max(0.12, xg_val / max(1, goals)), 2), scorer["id"]),
                commit=False,
            )
            if assister["id"] != scorer["id"]:
                db.execute("UPDATE players SET assists = assists + 1 WHERE id = ?", (assister["id"],), commit=False)

    return {"fixture_id": fixture_id, "home_goals": h_goals, "away_goals": a_goals}
