"""Fast 1908 World Generator (1-100 Attributes, Expanded U15/U18 Academies, Pioneers & Anime Packs)."""
from __future__ import annotations

import json
import random
from typing import Any

from backend.constants import (
    ALL_ATTRS,
    DEFAULT_DELEGATION,
    FORMATIONS,
    GK_ATTRS,
    PLAYER_TRAITS_CATALOG,
    TACTICAL_PRESETS,
    UNIQUE_SKILLS_EFFECTS,
)
from backend.db.database import DATA_DIR, Database
from backend.generators.world_data import CLUB_LORE, FIRST_NAMES, LAST_NAMES, LEAGUES_CLUBS, NATIONS_DATA
from backend.systems.tactics_fit import calculate_role_suitability

# Position attribute offsets on the 1-100 detailed scale
POS_WEIGHTS_100: dict[str, dict[str, int]] = {
    "GK": {
        "gk_reflexes": 24, "gk_handling": 24, "gk_one_on_ones": 20, "gk_aerial_reach": 20,
        "positioning": 14, "concentration": 14, "agility": 10, "jumping_reach": 10,
        "finishing": -30, "dribbling": -24, "crossing": -24, "tackling": -20, "off_the_ball": -24,
    },
    "DC": {
        "marking": 18, "tackling": 18, "heading": 18, "positioning": 18, "jumping_reach": 14,
        "strength": 14, "bravery": 14, "concentration": 10, "finishing": -20, "crossing": -15, "flair": -14,
    },
    "DL": {
        "tackling": 14, "marking": 10, "crossing": 14, "pace": 14, "acceleration": 14,
        "stamina": 14, "work_rate": 10, "positioning": 10, "finishing": -15,
    },
    "DR": {
        "tackling": 14, "marking": 10, "crossing": 14, "pace": 14, "acceleration": 14,
        "stamina": 14, "work_rate": 10, "positioning": 10, "finishing": -15,
    },
    "WBL": {
        "crossing": 15, "pace": 15, "acceleration": 14, "stamina": 18, "work_rate": 14,
        "dribbling": 10, "tackling": 10, "off_the_ball": 10,
    },
    "WBR": {
        "crossing": 15, "pace": 15, "acceleration": 14, "stamina": 18, "work_rate": 14,
        "dribbling": 10, "tackling": 10, "off_the_ball": 10,
    },
    "DM": {
        "tackling": 15, "positioning": 18, "passing": 14, "work_rate": 14, "stamina": 14,
        "anticipation": 14, "decisions": 14, "marking": 14, "teamwork": 14, "finishing": -15,
    },
    "MC": {
        "passing": 18, "vision": 15, "first_touch": 14, "decisions": 14, "teamwork": 14,
        "stamina": 14, "technique": 14, "work_rate": 10, "composure": 10,
    },
    "ML": {"crossing": 15, "dribbling": 14, "pace": 14, "acceleration": 14, "stamina": 14, "technique": 10, "off_the_ball": 10},
    "MR": {"crossing": 15, "dribbling": 14, "pace": 14, "acceleration": 14, "stamina": 14, "technique": 10, "off_the_ball": 10},
    "AML": {
        "dribbling": 18, "pace": 15, "acceleration": 18, "flair": 15, "technique": 14,
        "crossing": 10, "finishing": 10, "off_the_ball": 14, "agility": 14, "marking": -15, "tackling": -15,
    },
    "AMR": {
        "dribbling": 18, "pace": 15, "acceleration": 18, "flair": 15, "technique": 14,
        "crossing": 10, "finishing": 10, "off_the_ball": 14, "agility": 14, "marking": -15, "tackling": -15,
    },
    "AMC": {
        "passing": 18, "vision": 18, "technique": 18, "first_touch": 18, "flair": 14,
        "dribbling": 14, "composure": 14, "decisions": 14, "off_the_ball": 14, "marking": -15, "tackling": -15,
    },
    "ST": {
        "finishing": 22, "off_the_ball": 18, "composure": 18, "anticipation": 15,
        "first_touch": 14, "pace": 10, "acceleration": 10, "heading": 10, "strength": 10,
        "marking": -24, "tackling": -24,
    },
}

SECONDARY_POS_MAP = {
    "GK": "", "DC": "DM", "DL": "WBL,ML", "DR": "WBR,MR",
    "WBL": "DL,ML", "WBR": "DR,MR", "DM": "MC,DC", "MC": "DM,AMC",
    "ML": "AML,DL", "MR": "AMR,DR", "AML": "AMR,ST,AMC", "AMR": "AML,ST,AMC",
    "AMC": "MC,ST", "ST": "AML,AMR,AMC",
}

SENIOR_ROSTER_BLUEPRINT = [
    "GK", "GK",
    "DL", "DL", "DC", "DC", "DC", "DC", "DR", "DR",
    "DM", "DM", "MC", "MC", "MC", "AMC",
    "AML", "AML", "AMR", "AMR",
    "ST", "ST",
]  # 22 senior players

# Expanded U18 & U15 Academy rosters (14 players each per club!)
EXPANDED_YOUTH_BLUEPRINT = [
    "GK", "GK",
    "DL", "DC", "DC", "DR",
    "DM", "MC", "MC", "AMC",
    "AML", "AMR",
    "ST", "ST",
]  # 14 players for U18 + 14 players for U15 = 28 academy players/club


def clamp(v: int, lo: int = 1, hi: int = 100) -> int:
    return max(lo, min(hi, v))


def generate_attributes_100(
    pos: str, ca: int, rng: random.Random, overrides: dict[str, int] | None = None
) -> dict[str, int]:
    """Generate granular 1-100 attributes aligned to position and CA."""
    base = 20.0 + (ca / 200.0) * 60.0
    weights = POS_WEIGHTS_100.get(pos, {})
    attrs: dict[str, int] = {}
    for a in ALL_ATTRS:
        if pos != "GK" and a in GK_ATTRS:
            attrs[a] = clamp(rng.randint(5, 24), 1, 100)
            continue
        w = weights.get(a, 0)
        val = int(round(base + w * 0.72 + rng.gauss(0, 7.5)))
        attrs[a] = clamp(val, 1, 100)
    if overrides:
        for k, v in overrides.items():
            if k in attrs:
                iv = int(v)
                attrs[k] = clamp(iv * 5 if iv <= 20 else iv, 1, 100)
    return attrs


def build_press_report(pos: str, attrs: dict[str, int], ca: int, pa: int, age: int, squad_status: str) -> str:
    """Synthesize a newspaper & tactical analyst scouting report from a player's top attributes."""
    non_gk = [a for a in ALL_ATTRS if a not in GK_ATTRS] if pos != "GK" else GK_ATTRS + ["positioning", "concentration"]
    top_3 = sorted(non_gk, key=lambda k: attrs.get(k, 50), reverse=True)[:3]
    top_labels = [k.replace("gk_", "GK ").replace("_", " ").title() for k in top_3]
    tier_desc = (
        "world-class headline performer" if ca >= 160
        else ("established top-division starter" if ca >= 140
              else ("reliable professional" if ca >= 115 else "developing prospect"))
    )
    pot_note = (
        " Scouts and press analysts unanimously flag him as a generational prodigy." if (age <= 18 and pa >= 175)
        else (" Shows clear headroom to grow into a first-team mainstay." if pa - ca >= 28 else "")
    )
    return (
        f"Press & Analyst Evaluation: Rated as a {tier_desc} ({pos}, Age {age}). "
        f"Stands out particularly for {top_labels[0]} ({attrs[top_3[0]]}), {top_labels[1]} ({attrs[top_3[1]]}), "
        f"and {top_labels[2]} ({attrs[top_3[2]]}).{pot_note}"
    )


def estimate_market_value(ca: int, pa: int, age: int, squad_status: str) -> int:
    if squad_status == "u15":
        base = max(60_000, int(((max(80, pa) - 70) ** 2.2) * 35))
        return int(round(base / 10_000) * 10_000)
    age_factor = 1.25 if age <= 21 else (1.1 if age <= 26 else (0.75 if age <= 30 else 0.35))
    potential_bonus = max(0, pa - ca) * (1.3 if age <= 21 else 0.3)
    score = max(10, ca + potential_bonus * 0.45 - 85)
    raw = int((score ** 2.65) * 42 * age_factor)
    return max(75_000, int(round(raw / 25_000) * 25_000))


def estimate_wage(ca: int, age: int, squad_status: str) -> int:
    if squad_status == "u15":
        return 250
    if squad_status == "u18":
        return max(500, int((ca ** 1.7) * 0.45))
    raw = int(max(1_500, ((max(50, ca - 60)) ** 2.35) * 2.4))
    return int(round(raw / 500) * 500)


def pick_traits(pos: str, ca: int, rng: random.Random) -> list[str]:
    if ca < 125 or rng.random() > 0.45:
        return []
    pos_pools = {
        "ST": ["Places Shots", "Shoots With Power", "Likes to Beat Offside Trap", "Moves Into Channels", "Tries First Time Shots"],
        "AMC": ["Tries Killer Balls Often", "Plays One-Twos", "Curls Ball", "Dictates Tempo", "Arrives Late in Opponent's Area"],
        "AML": ["Cuts Inside From Both Wings", "Runs With Ball Often", "Knocks Ball Past Opponent", "Curls Ball"],
        "AMR": ["Cuts Inside From Both Wings", "Runs With Ball Often", "Knocks Ball Past Opponent", "Curls Ball"],
        "MC": ["Dictates Tempo", "Tries Killer Balls Often", "Plays One-Twos", "Switches Ball to Other Flank"],
        "DM": ["Dictates Tempo", "Stays Back At All Times", "Marks Opponent Tightly"],
        "DC": ["Marks Opponent Tightly", "Stays Back At All Times", "Dives Into Tackles"],
        "DL": ["Gets Forward Whenever Possible", "Runs With Ball Often"],
        "DR": ["Gets Forward Whenever Possible", "Runs With Ball Often"],
    }
    pool = pos_pools.get(pos, PLAYER_TRAITS_CATALOG[:5])
    count = 2 if ca >= 155 and rng.random() < 0.5 else 1
    return rng.sample(pool, k=min(count, len(pool)))


def default_club_tactic(club_rep: int, nation_code: str, rng: random.Random) -> dict[str, Any]:
    if nation_code == "ENG" and rng.random() < 0.45:
        formation = rng.choice(["2-3-5 Pyramid (1908)", "3-2-5 WM (Classic)", "4-4-2"])
    else:
        formation = rng.choice(list(FORMATIONS.keys()))
    if club_rep >= 172:
        preset_name = rng.choice(["Gegenpress", "Tiki-Taka", "Scottish Passing Game (1908)", "Control Possession", "Total Football"])
    elif club_rep >= 152:
        preset_name = rng.choice(["Control Possession", "Scottish Passing Game (1908)", "Wing Play", "Fluid Counter-Attack", "Vertical Tiki-Taka"])
    else:
        preset_name = rng.choice(["English Kick-and-Rush (1908)", "Fluid Counter-Attack", "Catenaccio", "Route One", "Wing Play"])
    preset = dict(TACTICAL_PRESETS[preset_name])
    slots = [
        {"slot": s["slot"], "pos": s["pos"], "role": s["default_role"], "duty": s["default_duty"], "player_id": None}
        for s in FORMATIONS[formation]
    ]
    return {
        "formation": formation,
        "preset": preset_name,
        **{k: preset[k] for k in preset if k != "description"},
        "slots": slots,
        "bench_ids": [],
    }


def auto_pick_club_lineup(db: Database, club_id: int, rotate_tired: bool = False, save_to_db: bool = True) -> dict[str, Any]:
    """Select optimal XI using Role & Position Suitability (not raw CA!) + optional fatigue rotation."""
    club = db.query_one("SELECT tactic_json FROM clubs WHERE id = ?", (club_id,))
    if not club:
        return {}
    tactic = json.loads(club["tactic_json"]) if club["tactic_json"] else default_club_tactic(140, "ENG", random.Random(club_id))
    players = db.query_all(
        "SELECT * FROM players WHERE club_id = ? AND squad_status = 'senior' ORDER BY ca DESC",
        (club_id,),
    )
    if len(players) < 11:
        extra = db.query_all(
            "SELECT * FROM players WHERE club_id = ? AND squad_status IN ('u18', 'u15') ORDER BY ca DESC",
            (club_id,),
        )
        players.extend(extra)

    used: set[int] = set()
    for slot in tactic["slots"]:
        target_pos = slot["pos"]
        role = slot.get("role", "Central Midfielder")
        duty = slot.get("duty", "Support")
        best_p = None
        best_score = -9999.0
        for p in players:
            if p["id"] in used:
                continue
            unavail = -300.0 if (p["injury_days"] > 0 or p["on_strike"] > 0) else 0.0
            fit_pen = -(100 - p["fitness"]) * (0.95 if rotate_tired and p["fitness"] < 76 else 0.35)
            suit = calculate_role_suitability(p, target_pos, role, duty)
            # Primarily driven by Role Suitability & Tactical Fit + Sharpness, NOT blind CA!
            score = suit["fit_score"] * 1.35 + (p["sharpness"] - 70) * 0.12 + fit_pen + unavail
            if score > best_score:
                best_score = score
                best_p = p
        if best_p:
            slot["player_id"] = best_p["id"]
            used.add(best_p["id"])

    # Pick balanced 7-man bench (1 GK + defenders/midfielders/forwards)
    avail_bench = [p for p in players if p["id"] not in used and p["injury_days"] == 0 and p["on_strike"] == 0]
    bench_ids: list[int] = []
    gk_sub = next((p for p in avail_bench if p["primary_position"] == "GK"), None)
    if gk_sub:
        bench_ids.append(gk_sub["id"])
    for p in sorted(avail_bench, key=lambda x: (x["fitness"] * 0.4 + x["ca"] * 0.6), reverse=True):
        if p["id"] not in bench_ids and len(bench_ids) < 7:
            bench_ids.append(p["id"])
    tactic["bench_ids"] = bench_ids
    if save_to_db:
        db.execute("UPDATE clubs SET tactic_json = ? WHERE id = ?", (json.dumps(tactic), club_id), commit=False)
    return tactic


def _build_player_tuple(
    first_name: str,
    last_name: str,
    nation_id: int,
    club_id: int | None,
    squad_status: str,
    age: int,
    season_year: int,
    pos: str,
    ca: int,
    pa: int,
    rng: random.Random,
    origin_pack: str = "procedural",
    pack_notes: str = "",
    preferred_foot: str | None = None,
    height_cm: int | None = None,
    secondary_positions: str | None = None,
    traits: list[str] | None = None,
    unique_skills: list[str] | None = None,
    press_report: str = "",
    attr_overrides: dict[str, int] | None = None,
    alt_first_name: str = "",
    alt_last_name: str = "",
) -> tuple[Any, ...]:
    birth_year = season_year - age
    dob = f"{birth_year}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    height = height_cm or (rng.randint(182, 196) if pos in ("GK", "DC") else rng.randint(168, 188))
    foot = preferred_foot or ("Left" if rng.random() < 0.24 else ("Either" if rng.random() < 0.08 else "Right"))
    sec = secondary_positions if secondary_positions is not None else SECONDARY_POS_MAP.get(pos, "")
    attrs = generate_attributes_100(pos, ca, rng, overrides=attr_overrides)
    market_val = estimate_market_value(ca, pa, age, squad_status)
    wage = estimate_wage(ca, age, squad_status)
    expiry_year = season_year + rng.randint(1, 4)
    contract_expiry = f"{expiry_year}-06-30"
    release_clause = int(market_val * 2.2) if ca >= 145 and rng.random() < 0.30 else 0
    player_traits = traits if traits is not None else pick_traits(pos, ca, rng)
    u_skills = unique_skills if unique_skills is not None else []
    report = press_report or build_press_report(pos, attrs, ca, pa, age, squad_status)
    afn = alt_first_name or first_name
    aln = alt_last_name or last_name

    base_fields = [
        first_name, last_name, afn, aln, None, nation_id, club_id, squad_status,
        age, dob, height, foot, pos, sec,
        ca, pa, max(40, int(ca * 0.92)),
        market_val, wage, contract_expiry, release_clause,
        "contracted", 0, 0, 0,
        rng.randint(68, 86), rng.randint(90, 100), rng.randint(80, 96),
        0, "", "Balanced", origin_pack, pack_notes, report,
        json.dumps(player_traits), json.dumps(u_skills),
    ]
    attr_fields = [attrs[a] for a in ALL_ATTRS]
    return tuple(base_fields + attr_fields)


PLAYER_INSERT_SQL = (
    "INSERT INTO players ("
    "first_name, last_name, alt_first_name, alt_last_name, common_name, nation_id, club_id, squad_status, "
    "age, dob, height_cm, preferred_foot, primary_position, secondary_positions, "
    "ca, pa, reputation, market_value, wage, contract_expiry, release_clause, "
    "retained_status, on_strike, transfer_listed, asking_price, "
    "morale, fitness, sharpness, injury_days, injury_type, training_focus, "
    "origin_pack, pack_notes, press_report, traits_json, unique_skills_json, "
    + ", ".join(ALL_ATTRS)
    + ") VALUES ("
    + ", ".join(["?"] * (36 + len(ALL_ATTRS)))
    + ")"
)


def _load_pack_players(
    pack_file: str,
    allowed_sources: list[str] | None,
    nation_id_by_code: dict[str, int],
    club_id_by_short: dict[str, int],
    fallback_clubs: list[int],
    season_year: int,
    rng: random.Random,
) -> list[tuple[Any, ...]]:
    path = DATA_DIR / "packs" / pack_file
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[tuple[Any, ...]] = []
    for ap in data.get("players", []):
        if allowed_sources is not None and ap.get("origin_pack") not in allowed_sources:
            continue
        ncode = ap.get("nation_code", "ENG")
        p_nid = nation_id_by_code.get(ncode, nation_id_by_code["ENG"])
        cid = club_id_by_short.get(ap.get("preferred_club_short", ""), rng.choice(fallback_clubs))
        # Also generate procedural alt name so player can switch Historical <-> Procedural anytime!
        pool_code = ncode if ncode in FIRST_NAMES else "ENG"
        afn = rng.choice(FIRST_NAMES[pool_code])
        aln = rng.choice(LAST_NAMES[pool_code])
        out.append(
            _build_player_tuple(
                first_name=ap["first_name"],
                last_name=ap["last_name"],
                alt_first_name=afn,
                alt_last_name=aln,
                nation_id=p_nid,
                club_id=cid,
                squad_status=ap.get("squad_status", "senior"),
                age=int(ap["age"]),
                season_year=season_year,
                pos=ap["primary_position"],
                ca=int(ap["ca"]),
                pa=int(ap["pa"]),
                rng=rng,
                origin_pack=ap["origin_pack"],
                pack_notes=ap.get("pack_notes", ""),
                press_report=ap.get("press_report", ""),
                preferred_foot=ap.get("preferred_foot", "Right"),
                height_cm=int(ap.get("height_cm", 178)),
                secondary_positions=ap.get("secondary_positions", ""),
                traits=ap.get("traits", []),
                unique_skills=ap.get("unique_skills", []),
                attr_overrides=ap.get("attr_overrides", {}),
            )
        )
    return out


def generate_world(
    db: Database,
    save_name: str,
    manager_name: str,
    season_year: int = 1908,
    name_mode: str = "historical",  # 'historical' (1908 pioneers) or 'procedural'
    anime_pack_enabled: bool = True,
    anime_sources: list[str] | None = None,
    language: str = "en",
    seed: int | None = None,
) -> dict[str, Any]:
    """Generate the complete 1908 European world (192 Nickname Clubs, Senior 22 + U18 14 + U15 14) + Packs."""
    rng = random.Random(seed if seed is not None else random.randint(1, 999_999))
    db.init_schema()

    nation_id_by_code: dict[str, int] = {}
    for name, code, confed, rep in NATIONS_DATA:
        nid = db.execute(
            "INSERT INTO nations (name, code, confederation, reputation) VALUES (?, ?, ?, ?)",
            (name, code, confed, rep),
            commit=False,
        )
        nation_id_by_code[code] = nid

    cl_id = db.execute(
        "INSERT INTO competitions (name, short_name, nation_id, comp_type, tier, reputation) VALUES (?, ?, NULL, 'continental_cl', 1, 200)",
        ("European Champions Cup", "UCL"),
        commit=False,
    )
    el_id = db.execute(
        "INSERT INTO competitions (name, short_name, nation_id, comp_type, tier, reputation) VALUES (?, ?, NULL, 'continental_el', 2, 175)",
        ("European Europa Cup", "UEL"),
        commit=False,
    )

    club_rows_info: list[dict[str, Any]] = []
    club_id_by_short: dict[str, int] = {}
    foreign_codes = list(FIRST_NAMES.keys())

    for ncode, cfg in LEAGUES_CLUBS.items():
        nid = nation_id_by_code[ncode]
        t1_id = db.execute(
            """
            INSERT INTO competitions (name, short_name, nation_id, comp_type, tier, reputation, promotion_spots, relegation_spots)
            VALUES (?, ?, ?, 'league', 1, ?, 0, 3)
            """,
            (cfg["t1_name"], cfg["t1_short"], nid, 185 if ncode in ("ENG", "ESP") else 178),
            commit=False,
        )
        t2_id = db.execute(
            """
            INSERT INTO competitions (name, short_name, nation_id, comp_type, tier, reputation, promotion_spots, relegation_spots)
            VALUES (?, ?, ?, 'league', 2, ?, 3, 0)
            """,
            (cfg["t2_name"], cfg["t2_short"], nid, 145),
            commit=False,
        )
        db.execute(
            """
            INSERT INTO competitions (name, short_name, nation_id, comp_type, tier, reputation)
            VALUES (?, ?, ?, 'domestic_cup', 1, 165)
            """,
            (cfg["cup_name"], cfg["cup_short"], nid),
            commit=False,
        )

        for tier_idx, tier_list in ((1, cfg["tier1"]), (2, cfg["tier2"])):
            lid = t1_id if tier_idx == 1 else t2_id
            for name, short, pcol, scol, rep, stad, cap, city in tier_list:
                lore = CLUB_LORE.get(short)
                founded = lore[1] if lore else rng.randint(1878, 1907)
                ai_mgr = lore[2] if lore else f"{rng.choice(FIRST_NAMES[ncode])} {rng.choice(LAST_NAMES[ncode])}"
                honors = lore[3] if lore else ([f"Regional Cup ({rng.randint(1895, 1907)})"] if rep >= 158 else [])
                hist = lore[4] if lore else f"Founded in {founded} in {city}, {name} compete proudly in the {cfg['t1_name'] if tier_idx == 1 else cfg['t2_name']} at {stad}."

                if rep >= 180:
                    bal, tbud, wbud, exp = rng.randint(120_000_000, 260_000_000), rng.randint(65_000_000, 140_000_000), rng.randint(2_500_000, 4_200_000), "Challenge for the Title"
                elif rep >= 165:
                    bal, tbud, wbud, exp = rng.randint(55_000_000, 130_000_000), rng.randint(28_000_000, 65_000_000), rng.randint(1_200_000, 2_400_000), "Qualify for European Champions Cup"
                elif rep >= 150:
                    bal, tbud, wbud, exp = rng.randint(22_000_000, 58_000_000), rng.randint(10_000_000, 28_000_000), rng.randint(550_000, 1_150_000), "Top-Half Finish"
                elif tier_idx == 1:
                    bal, tbud, wbud, exp = rng.randint(12_000_000, 25_000_000), rng.randint(4_000_000, 12_000_000), rng.randint(300_000, 550_000), "Avoid Relegation"
                else:
                    bal, tbud, wbud, exp = rng.randint(5_000_000, 18_000_000), rng.randint(1_500_000, 8_000_000), rng.randint(160_000, 420_000), ("Push for Promotion" if rep >= 140 else "Mid-Table Finish")

                youth_rating = clamp(int((rep - 85) / 5.5) + rng.randint(-2, 3), 6, 20)
                academy_fac = clamp(youth_rating + rng.randint(-2, 2), 6, 20)
                train_fac = clamp(int((rep - 80) / 5.5) + rng.randint(-1, 2), 7, 20)
                tactic = default_club_tactic(rep, ncode, rng)

                cid = db.execute(
                    """
                    INSERT INTO clubs (
                        name, short_name, city, founded_year, manager_name, nation_id, league_id,
                        primary_color, secondary_color, reputation, stadium_name, stadium_capacity,
                        balance, transfer_budget, wage_budget, youth_rating, academy_facilities,
                        training_facilities, board_confidence, board_expectation, honors_json,
                        history_text, tactic_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 68, ?, ?, ?, ?)
                    """,
                    (
                        name, short, city, founded, ai_mgr, nid, lid,
                        pcol, scol, rep, stad, cap, bal, tbud, wbud,
                        youth_rating, academy_fac, train_fac, exp,
                        json.dumps(honors), hist, json.dumps(tactic),
                    ),
                    commit=False,
                )
                club_id_by_short[short] = cid
                club_rows_info.append({
                    "id": cid, "nation_code": ncode, "nation_id": nid,
                    "reputation": rep, "youth_rating": youth_rating, "tier": tier_idx,
                })

    # Bulk-Generate 50 players/club (Senior 22 + U18 14 + U15 Academy 14) = ~9,600 players!
    player_tuples: list[tuple[Any, ...]] = []
    for c in club_rows_info:
        cid, ncode, rep, yr = c["id"], c["nation_code"], c["reputation"], c["youth_rating"]

        # Senior (22)
        for idx, pos in enumerate(SENIOR_ROSTER_BLUEPRINT):
            p_code = ncode if rng.random() < 0.72 else rng.choice(foreign_codes)
            p_nid = nation_id_by_code[p_code]
            fn, ln = rng.choice(FIRST_NAMES[p_code]), rng.choice(LAST_NAMES[p_code])
            is_starter = idx % 2 == 0 or idx < 11
            age = rng.randint(19, 34)
            ca = clamp(int(rep * 0.84) + (rng.randint(-4, 12) if is_starter else rng.randint(-14, 2)), 82, 182)
            pa = clamp(ca + (rng.randint(8, 34) if age <= 22 else rng.randint(0, 8)), ca, 195)
            player_tuples.append(_build_player_tuple(fn, ln, p_nid, cid, "senior", age, season_year, pos, ca, pa, rng))

        # Expanded U18 Youth Squad (14)
        for pos in EXPANDED_YOUTH_BLUEPRINT:
            p_code = ncode if rng.random() < 0.86 else rng.choice(foreign_codes)
            p_nid = nation_id_by_code[p_code]
            fn, ln = rng.choice(FIRST_NAMES[p_code]), rng.choice(LAST_NAMES[p_code])
            age = rng.randint(16, 18)
            ca = clamp(int(rep * 0.56 + yr * 1.1 + rng.randint(-8, 11)), 68, 136)
            pa = clamp(int(ca + 22 + yr * 1.6 + rng.randint(-10, 35)), ca + 8, 193)
            player_tuples.append(_build_player_tuple(fn, ln, p_nid, cid, "u18", age, season_year, pos, ca, pa, rng))

        # Expanded U15 Academy (14) — ages 13 to 15
        for pos in EXPANDED_YOUTH_BLUEPRINT:
            p_code = ncode if rng.random() < 0.92 else rng.choice(foreign_codes)
            p_nid = nation_id_by_code[p_code]
            fn, ln = rng.choice(FIRST_NAMES[p_code]), rng.choice(LAST_NAMES[p_code])
            age = rng.randint(13, 15)
            ca = clamp(int(rep * 0.44 + yr * 1.2 + rng.randint(-8, 10)), 52, 116)
            wonderkid_spike = rng.randint(18, 42) if rng.random() < (0.045 + yr * 0.005) else 0
            pa = clamp(int(ca + 32 + yr * 1.9 + rng.randint(-8, 28) + wonderkid_spike), ca + 15, 196)
            player_tuples.append(_build_player_tuple(fn, ln, p_nid, cid, "u15", age, season_year, pos, ca, pa, rng))

    tier1_club_ids = [c["id"] for c in club_rows_info if c["tier"] == 1]

    # Always inject 1908 Pioneers Pack (so switching Historical <-> Procedural name mode works seamlessly!)
    pioneer_tuples = _load_pack_players(
        "pioneers_1908.json", None, nation_id_by_code, club_id_by_short, tier1_club_ids, season_year, rng
    )
    player_tuples.extend(pioneer_tuples)

    # Optional Season 1 Anime Pack (Blue Lock, Ao Ashi, Captain Tsubasa)
    anime_count = 0
    active_sources = anime_sources if anime_sources is not None else ["blue_lock", "ao_ashi", "captain_tsubasa"]
    if anime_pack_enabled and active_sources:
        anime_tuples = _load_pack_players(
            "anime_pack.json", active_sources, nation_id_by_code, club_id_by_short, tier1_club_ids, season_year, rng
        )
        player_tuples.extend(anime_tuples)
        anime_count = len(anime_tuples)

    db.executemany(PLAYER_INSERT_SQL, player_tuples, commit=False)

    for c in club_rows_info:
        auto_pick_club_lineup(db, c["id"])

    start_date = f"{season_year}-07-15"
    db.set_meta("save_name", save_name, commit=False)
    db.set_meta("manager_name", manager_name, commit=False)
    db.set_meta("season_year", season_year, commit=False)
    db.set_meta("current_date", start_date, commit=False)
    db.set_meta("name_mode", name_mode, commit=False)
    db.set_meta("language", language, commit=False)
    db.set_meta("anime_pack_enabled", "1" if anime_pack_enabled else "0", commit=False)
    db.set_meta("anime_sources", ",".join(active_sources), commit=False)
    db.set_meta("union_tension", "48", commit=False)  # 1908 Players' Union active tension!
    db.set_meta("wage_cap_active", "1", commit=False)
    db.set_meta("delegation_json", json.dumps(DEFAULT_DELEGATION), commit=False)
    db.set_meta("manager_context_json", json.dumps({
        "trophies_won": 0, "win_streak": 0, "unbeaten_streak": 0, "loss_streak": 0,
        "last_10": [], "last_formation": "", "same_formation_unbeaten": 0, "total_matches": 0, "total_wins": 0,
    }), commit=False)
    db.set_meta("cl_comp_id", cl_id, commit=False)
    db.set_meta("el_comp_id", el_id, commit=False)
    db.conn.commit()

    return {
        "nations": len(NATIONS_DATA),
        "clubs": len(club_rows_info),
        "players": len(player_tuples),
        "pioneer_players": len(pioneer_tuples),
        "anime_players": anime_count,
        "start_date": start_date,
    }


def generate_annual_u15_intake(db: Database, season_year: int, user_club_id: int | None = None) -> int:
    """Generate 6 new 13-15yo U15 Academy prospects per club each spring."""
    rng = random.Random(season_year * 31337)
    clubs = db.query_all(
        """
        SELECT c.id, c.name, c.reputation, c.youth_rating, n.id AS nation_id, n.code AS nation_code
        FROM clubs c JOIN nations n ON c.nation_id = n.id
        """
    )
    nation_id_by_code = {r["code"]: r["id"] for r in db.query_all("SELECT id, code FROM nations")}
    foreign_codes = list(FIRST_NAMES.keys())
    new_players: list[tuple[Any, ...]] = []
    user_highlights: list[str] = []

    for c in clubs:
        yr, rep, ncode = c["youth_rating"], c["reputation"], c["nation_code"]
        intake_positions = rng.sample(["GK", "DC", "DL", "DR", "DM", "MC", "AMC", "AML", "AMR", "ST"], k=6)
        for pos in intake_positions:
            p_code = ncode if rng.random() < 0.90 else rng.choice(foreign_codes)
            p_nid = nation_id_by_code.get(p_code, c["nation_id"])
            fn, ln = rng.choice(FIRST_NAMES[p_code]), rng.choice(LAST_NAMES[p_code])
            age = rng.randint(13, 15)
            ca = clamp(int(rep * 0.43 + yr * 1.25 + rng.randint(-8, 10)), 52, 114)
            gem = rng.randint(20, 42) if rng.random() < (0.055 + yr * 0.006) else 0
            pa = clamp(int(ca + 32 + yr * 1.9 + rng.randint(-6, 26) + gem), ca + 15, 196)
            new_players.append(_build_player_tuple(fn, ln, p_nid, c["id"], "u15", age, season_year, pos, ca, pa, rng))
            if user_club_id and c["id"] == user_club_id:
                star_note = " (Generational Talent!)" if pa >= 170 else (" (High Potential)" if pa >= 150 else "")
                user_highlights.append(f"- {fn} {ln} ({pos}, Age {age}) — Est. PA {pa}{star_note}")

    db.executemany(PLAYER_INSERT_SQL, new_players, commit=False)
    if user_club_id and user_highlights:
        cur_date = db.get_meta("current_date", f"{season_year}-03-15") or f"{season_year}-03-15"
        db.add_inbox(
            msg_date=cur_date,
            sender="Head of Youth Development",
            subject="Annual U15 Academy Intake Arrived",
            body="Our scouts have finalized this year's U15 Academy intake:\n\n" + "\n".join(user_highlights)
            + "\n\nVisit the U15 Academy Hub to assign Training Focus or fast-track standout prospects.",
            category="academy",
            commit=False,
        )
    db.conn.commit()
    return len(new_players)
