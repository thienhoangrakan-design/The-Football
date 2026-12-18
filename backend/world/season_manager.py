"""Season fixture generation, 1908 Players' Union strike events, Retain & Transfer rollover & Scout mail delivery."""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

from backend.db.database import Database
from backend.engine.match_engine import quick_simulate_fixture
from backend.generators.world_gen import generate_annual_u15_intake
from backend.systems.ai_clubs import run_ai_club_transfer_activity
from backend.systems.delegation import get_delegation, run_delegated_staff_tasks
from backend.systems.interviews import create_union_strike_interview
from backend.systems.loans import process_expired_loans
from backend.systems.management import process_arriving_scout_reports


def _round_robin_pairs(club_ids: list[int], rng: random.Random) -> list[list[tuple[int, int]]]:
    teams = list(club_ids)
    rng.shuffle(teams)
    if len(teams) % 2 == 1:
        teams.append(-1)
    n = len(teams)
    first_half: list[list[tuple[int, int]]] = []
    for r in range(n - 1):
        round_matches: list[tuple[int, int]] = []
        for i in range(n // 2):
            t1, t2 = teams[i], teams[n - 1 - i]
            if t1 != -1 and t2 != -1:
                round_matches.append((t1, t2) if r % 2 == 0 else (t2, t1))
        first_half.append(round_matches)
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    second_half = [[(away, home) for home, away in rnd] for rnd in first_half]
    return first_half + second_half


def generate_season_fixtures(db: Database, season_year: int) -> int:
    rng = random.Random(season_year * 1009)
    fixtures_to_insert: list[tuple[Any, ...]] = []

    leagues = db.query_all("SELECT id, name, nation_id, tier FROM competitions WHERE comp_type = 'league'")
    league_start = date(season_year, 8, 15)

    for lg in leagues:
        clubs = db.query_all("SELECT id FROM clubs WHERE league_id = ? ORDER BY id", (lg["id"],))
        cids = [c["id"] for c in clubs]
        rounds = _round_robin_pairs(cids, rng)
        for md_idx, pairs in enumerate(rounds, start=1):
            day_offset = int(round((md_idx - 1) * (276.0 / max(1, len(rounds) - 1))))
            mdate = (league_start + timedelta(days=day_offset)).isoformat()
            for h, a in pairs:
                fixtures_to_insert.append((season_year, lg["id"], f"Matchday {md_idx}", md_idx, mdate, h, a))

    cups = db.query_all("SELECT id, nation_id FROM competitions WHERE comp_type = 'domestic_cup'")
    cup_r32_date = date(season_year, 10, 28).isoformat()
    for cup in cups:
        nation_clubs = db.query_all("SELECT id FROM clubs WHERE nation_id = ? ORDER BY reputation DESC LIMIT 32", (cup["nation_id"],))
        cids = [c["id"] for c in nation_clubs]
        rng.shuffle(cids)
        for i in range(0, len(cids) - 1, 2):
            fixtures_to_insert.append((season_year, cup["id"], "Round of 32", 1, cup_r32_date, cids[i], cids[i + 1]))

    cl = db.query_one("SELECT id FROM competitions WHERE comp_type = 'continental_cl'")
    el = db.query_one("SELECT id FROM competitions WHERE comp_type = 'continental_el'")
    top_tier_clubs = db.query_all(
        "SELECT c.id FROM clubs c JOIN competitions comp ON c.league_id = comp.id WHERE comp.tier = 1 ORDER BY c.reputation DESC"
    )
    cl_teams, el_teams = [c["id"] for c in top_tier_clubs[:16]], [c["id"] for c in top_tier_clubs[16:32]]
    rng.shuffle(cl_teams)
    rng.shuffle(el_teams)
    if cl:
        for i in range(0, len(cl_teams) - 1, 2):
            fixtures_to_insert.append((season_year, cl["id"], "Round of 16", 1, date(season_year, 11, 18).isoformat(), cl_teams[i], cl_teams[i + 1]))
    if el:
        for i in range(0, len(el_teams) - 1, 2):
            fixtures_to_insert.append((season_year, el["id"], "Round of 16", 1, date(season_year, 11, 19).isoformat(), el_teams[i], el_teams[i + 1]))

    db.executemany(
        "INSERT INTO fixtures (season_year, competition_id, round_name, matchday, match_date, home_club_id, away_club_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        fixtures_to_insert,
        commit=True,
    )
    return len(fixtures_to_insert)


def _advance_knockout_cups(db: Database, season_year: int, cur_date: date) -> None:
    round_progression = {
        "Round of 32": ("Round of 16", 2, 35),
        "Round of 16": ("Quarter-Final", 3, 42),
        "Quarter-Final": ("Semi-Final", 4, 35),
        "Semi-Final": ("Final", 5, 28),
    }
    cups = db.query_all("SELECT id FROM competitions WHERE comp_type IN ('domestic_cup', 'continental_cl', 'continental_el')")
    rng = random.Random(season_year * 43 + cur_date.toordinal())

    for cup in cups:
        latest = db.query_one(
            """
            SELECT round_name, matchday, COUNT(*) AS total, SUM(played) AS done_cnt
            FROM fixtures WHERE season_year = ? AND competition_id = ?
            GROUP BY round_name, matchday ORDER BY matchday DESC LIMIT 1
            """,
            (season_year, cup["id"]),
        )
        if not latest or latest["total"] != latest["done_cnt"] or latest["round_name"] not in round_progression:
            continue
        next_name, next_md, days_ahead = round_progression[latest["round_name"]]
        if db.query_one("SELECT 1 FROM fixtures WHERE season_year = ? AND competition_id = ? AND round_name = ?", (season_year, cup["id"], next_name)):
            continue
        done_matches = db.query_all(
            "SELECT home_club_id, away_club_id, home_goals, away_goals, home_xg, away_xg FROM fixtures WHERE season_year = ? AND competition_id = ? AND round_name = ?",
            (season_year, cup["id"], latest["round_name"]),
        )
        winners = [
            m["home_club_id"] if (m["home_goals"] > m["away_goals"] or (m["home_goals"] == m["away_goals"] and m["home_xg"] >= m["away_xg"])) else m["away_club_id"]
            for m in done_matches
        ]
        rng.shuffle(winners)
        next_date = (cur_date + timedelta(days=days_ahead)).isoformat()
        rows = [(season_year, cup["id"], next_name, next_md, next_date, winners[i], winners[i + 1]) for i in range(0, len(winners) - 1, 2)]
        if rows:
            db.executemany(
                "INSERT INTO fixtures (season_year, competition_id, round_name, matchday, match_date, home_club_id, away_club_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                rows, commit=False,
            )


def _daily_injury_rehabilitation(db: Database, user_club_id: int, cur_date_str: str) -> None:
    """Progress multi-phase injury recovery (acute -> rehab -> match_sharpness -> fit) daily."""
    injured = db.query_all(
        "SELECT id, club_id, first_name, last_name, injury_days, injury_total_days, injury_type, injury_severity, rehab_phase FROM players WHERE injury_days > 0"
    )
    for p in injured:
        rem = p["injury_days"] - 1
        total = max(1, p["injury_total_days"] or p["injury_days"])
        if rem <= 0:
            # Returned to full training — enters 'match_sharpness' recovery phase until sharpness rebounds
            db.execute(
                """
                UPDATE players
                SET injury_days = 0, injury_type = '', injury_severity = '',
                    rehab_phase = 'match_sharpness', fitness = MAX(72, fitness), morale = MIN(100, morale + 6)
                WHERE id = ?
                """,
                (p["id"],),
                commit=False,
            )
            if p["club_id"] == user_club_id:
                db.add_inbox(
                    msg_date=cur_date_str,
                    sender="Head Physio",
                    subject=f"Medical Clearance: {p['first_name']} {p['last_name']} Returns to Training",
                    body=(
                        f"{p['first_name']} {p['last_name']} has completed rehabilitation from his {p['injury_type']}.\n"
                        f"Status: Rebuilding Match Sharpness — ease him back via bench appearances before risking 90 full minutes."
                    ),
                    category="news",
                    related_id=p["id"],
                    commit=False,
                )
        else:
            frac_done = 1.0 - (rem / total)
            phase = "rehab" if frac_done >= 0.45 else "acute"
            # Gradual morale recovery during late rehab phase
            mor_boost = 1 if (phase == "rehab" and rem % 5 == 0) else 0
            db.execute(
                "UPDATE players SET injury_days = ?, rehab_phase = ?, morale = MIN(100, morale + ?) WHERE id = ?",
                (rem, phase, mor_boost, p["id"]),
                commit=False,
            )
    # Mark match_sharpness players as fully fit once sharpness >= 78
    db.execute("UPDATE players SET rehab_phase = 'fit' WHERE rehab_phase = 'match_sharpness' AND sharpness >= 78", commit=False)


def _weekly_training_and_academy_growth(db: Database, user_club_id: int | None, cur_date_str: str) -> None:
    db.execute("UPDATE players SET fitness = MIN(100, fitness + 12), sharpness = MIN(100, sharpness + 3) WHERE injury_days = 0", commit=False)
    # Contract renewal reminder once a month on first Monday for user's key players expiring within 12 months
    if user_club_id and cur_date_str[8:10] in ("01", "02", "03", "04", "05", "06", "07"):
        exp_cutoff = f"{int(cur_date_str[:4]) + 1}-07-01"
        expiring = db.query_all(
            "SELECT first_name, last_name, primary_position, contract_expiry FROM players WHERE club_id = ? AND squad_status = 'senior' AND contract_expiry <= ? ORDER BY ca DESC LIMIT 5",
            (user_club_id, exp_cutoff),
        )
        if expiring:
            lines = [f"- {p['first_name']} {p['last_name']} ({p['primary_position']}) — expires {p['contract_expiry']}" for p in expiring]
            db.add_inbox(
                msg_date=cur_date_str,
                sender="Club Secretary",
                subject=f"Contract Renewal Reminder ({len(expiring)} Senior Player(s))",
                body="The following players enter the final year of their contracts (note: under 1908 Retain & Transfer, you keep registration rights, though unhappy players may push for higher pay):\n\n" + "\n".join(lines),
                category="board",
                commit=False,
            )
    focus_attr_map = {
        "Balanced": ["passing", "first_touch", "decisions", "stamina"],
        "Finishing": ["finishing", "composure", "off_the_ball", "technique"],
        "Playmaking": ["passing", "vision", "first_touch", "decisions"],
        "Wing Play": ["crossing", "dribbling", "pace", "acceleration"],
        "Defending": ["tackling", "marking", "positioning", "concentration"],
        "Physical": ["pace", "acceleration", "stamina", "strength"],
        "Goalkeeping": ["gk_reflexes", "gk_handling", "gk_one_on_ones", "positioning"],
        "Mental & Vision": ["vision", "anticipation", "decisions", "composure"],
    }
    prospects = db.query_all(
        """
        SELECT p.id, p.age, p.ca, p.pa, p.squad_status, p.determination, p.training_focus,
               p.primary_position, c.academy_facilities, c.training_facilities
        FROM players p JOIN clubs c ON p.club_id = c.id
        WHERE p.age <= 22 AND p.ca < p.pa
        """
    )
    rng = random.Random()
    for p in prospects:
        fac = p["academy_facilities"] if p["squad_status"] in ("u15", "u18") else p["training_facilities"]
        growth_chance = 0.06 + (fac / 20.0) * 0.09 + (p["determination"] / 100.0) * 0.06
        if p["squad_status"] == "u15":
            growth_chance *= 1.25
        if rng.random() < growth_chance:
            pool = focus_attr_map["Goalkeeping"] if p["primary_position"] == "GK" else focus_attr_map.get(p["training_focus"], focus_attr_map["Balanced"])
            attr = rng.choice(pool)
            db.execute(
                f"UPDATE players SET ca = MIN(pa, ca + 1), {attr} = MIN(100, {attr} + 2) WHERE id = ?",
                (p["id"],),
                commit=False,
            )


def _check_1908_players_union_event(db: Database, user_club_id: int, cur_date: date) -> None:
    """Periodic 1908 Players' Union strike agitation (strongest in UK, light ripple across Europe)."""
    club = db.query_one(
        "SELECT c.id, c.name, n.code AS nation_code FROM clubs c JOIN nations n ON c.nation_id = n.id WHERE c.id = ?",
        (user_club_id,),
    )
    if not club:
        return
    rng = random.Random(cur_date.toordinal() * 19 + user_club_id)
    tension = int(db.get_meta("union_tension", "48") or "48")
    is_uk = club["nation_code"] == "ENG"
    strike_chance = (0.14 if is_uk else 0.04) * (tension / 50.0)

    # Check once a month on the 1st
    if cur_date.day != 1:
        return
    tension = min(100, tension + (4 if is_uk else 1))
    db.set_meta("union_tension", tension, commit=False)

    already_striking = db.query_one("SELECT COUNT(*) AS c FROM players WHERE club_id = ? AND on_strike = 1", (user_club_id,))["c"]
    if already_striking == 0 and rng.random() < strike_chance:
        candidates = db.query_all(
            "SELECT id, first_name, last_name FROM players WHERE club_id = ? AND squad_status = 'senior' ORDER BY morale ASC, leadership DESC LIMIT 2",
            (user_club_id,),
        )
        if candidates:
            for p in candidates:
                db.execute("UPDATE players SET on_strike = 1, morale = MAX(25, morale - 8) WHERE id = ?", (p["id"],), commit=False)
            names = ", ".join(f"{p['first_name']} {p['last_name']}" for p in candidates)
            db.add_inbox(
                msg_date=cur_date.isoformat(),
                sender="Players' Union (Charlie Roberts)",
                subject=f"1908 Players' Union Strike Notice at {club['name']}!",
                body=(
                    f"Following Charlie Roberts's campaign against the wage ceiling, {names} have walked out of training "
                    f"and are currently ON STRIKE (unavailable for selection).\n\n"
                    f"Resolve this by answering the emergency Press Conference or negotiating concessions from the top Union bar."
                ),
                category="board",
                commit=False,
            )
            create_union_strike_interview(db, cur_date.isoformat(), club["name"], len(candidates), commit=False)


def get_league_table(db: Database, competition_id: int, season_year: int) -> list[dict[str, Any]]:
    clubs = db.query_all("SELECT id, name, short_name, primary_color FROM clubs WHERE league_id = ?", (competition_id,))
    table: dict[int, dict[str, Any]] = {
        c["id"]: {
            "club_id": c["id"], "name": c["name"], "short_name": c["short_name"],
            "primary_color": c["primary_color"],
            "played": 0, "won": 0, "drawn": 0, "lost": 0,
            "gf": 0, "ga": 0, "gd": 0, "points": 0, "xgf": 0.0, "xga": 0.0, "form": [],
        }
        for c in clubs
    }
    matches = db.query_all(
        """
        SELECT home_club_id, away_club_id, home_goals, away_goals, home_xg, away_xg
        FROM fixtures WHERE competition_id = ? AND season_year = ? AND played = 1
        ORDER BY match_date ASC, id ASC
        """,
        (competition_id, season_year),
    )
    for m in matches:
        h, a = table.get(m["home_club_id"]), table.get(m["away_club_id"])
        if not h or not a:
            continue
        hg, ag = m["home_goals"], m["away_goals"]
        h["played"] += 1
        a["played"] += 1
        h["gf"] += hg
        h["ga"] += ag
        a["gf"] += ag
        a["ga"] += hg
        h["xgf"] += m["home_xg"]
        h["xga"] += m["away_xg"]
        a["xgf"] += m["away_xg"]
        a["xga"] += m["home_xg"]
        if hg > ag:
            h["won"] += 1
            h["points"] += 3
            a["lost"] += 1
            h["form"].append("W")
            a["form"].append("L")
        elif ag > hg:
            a["won"] += 1
            a["points"] += 3
            h["lost"] += 1
            h["form"].append("L")
            a["form"].append("W")
        else:
            h["drawn"] += 1
            a["drawn"] += 1
            h["points"] += 1
            a["points"] += 1
            h["form"].append("D")
            a["form"].append("D")

    rows = list(table.values())
    for r in rows:
        r["gd"] = r["gf"] - r["ga"]
        r["xgf"] = round(r["xgf"], 2)
        r["xga"] = round(r["xga"], 2)
        r["form"] = r["form"][-5:]
    rows.sort(key=lambda r: (r["points"], r["gd"], r["gf"]), reverse=True)
    for idx, r in enumerate(rows, start=1):
        r["pos"] = idx
    return rows


def _rollover_season(db: Database, season_year: int, user_club_id: int | None) -> int:
    new_season = season_year + 1
    nations = db.query_all("SELECT id, name FROM nations WHERE id IN (SELECT DISTINCT nation_id FROM clubs)")
    summary_lines: list[str] = []

    for n in nations:
        t1 = db.query_one("SELECT id, name, relegation_spots FROM competitions WHERE nation_id = ? AND comp_type = 'league' AND tier = 1", (n["id"],))
        t2 = db.query_one("SELECT id, name, promotion_spots FROM competitions WHERE nation_id = ? AND comp_type = 'league' AND tier = 2", (n["id"],))
        if not t1 or not t2:
            continue
        t1_table = get_league_table(db, t1["id"], season_year)
        t2_table = get_league_table(db, t2["id"], season_year)
        if not t1_table or not t2_table:
            continue
        champ = t1_table[0]
        runner = t1_table[1] if len(t1_table) > 1 else champ
        db.execute("INSERT INTO season_history (season_year, competition_id, champion_club_id, runner_up_club_id) VALUES (?, ?, ?, ?)", (season_year, t1["id"], champ["club_id"], runner["club_id"]), commit=False)
        summary_lines.append(f"- {t1['name']}: Champions — {champ['name']} ({champ['points']} pts)")

        spots = min(3, t1["relegation_spots"], t2["promotion_spots"])
        for cid in [r["club_id"] for r in t1_table[-spots:]]:
            db.execute("UPDATE clubs SET league_id = ? WHERE id = ?", (t2["id"], cid), commit=False)
        for cid in [r["club_id"] for r in t2_table[:spots]]:
            db.execute("UPDATE clubs SET league_id = ? WHERE id = ?", (t1["id"], cid), commit=False)

    # Return any expired loans back to their parent clubs at end of season
    process_expired_loans(db, user_club_id, f"{new_season}-07-01")

    # Pre-Bosman Retain & Transfer: expired contracts become 'retained' (club keeps registration rights!)
    cutoff = f"{new_season}-07-01"
    db.execute(
        "UPDATE players SET retained_status = 'retained' WHERE club_id IS NOT NULL AND contract_expiry <= ?",
        (cutoff,),
        commit=False,
    )

    db.execute("UPDATE players SET age = age + 1, on_strike = 0", commit=False)
    db.execute("UPDATE players SET squad_status = 'u18' WHERE squad_status = 'u15' AND age >= 16", commit=False)
    db.execute("UPDATE players SET squad_status = 'senior' WHERE squad_status = 'u18' AND age >= 19", commit=False)
    db.execute(
        """
        UPDATE players
        SET apps = 0, goals = 0, assists = 0, xg_total = 0.0, shots_total = 0,
            shots_on_target = 0, rating_sum = 0.0, yellow_cards = 0, red_cards = 0,
            minutes_played = 0, clean_sheets = 0, fitness = 98, sharpness = 82
        """,
        commit=False,
    )
    db.set_meta("season_year", new_season, commit=False)
    db.set_meta("current_date", f"{new_season}-07-15", commit=False)
    db.add_inbox(
        msg_date=f"{new_season}-07-15",
        sender="Board of Directors",
        subject=f"Season {new_season}/{str(new_season + 1)[-2:]} Pre-Season Begins (Retain & Transfer Applied)",
        body="Last season's champions:\n" + "\n".join(summary_lines)
        + "\n\nUnder the Pre-Bosman Retain & Transfer system, players whose contracts expired remain registered to their clubs unless released.",
        category="board",
        commit=False,
    )
    db.conn.commit()
    generate_season_fixtures(db, new_season)
    return new_season


def advance_world(db: Database, max_days: int = 7) -> dict[str, Any]:
    user_club_id = int(db.get_meta("user_club_id", "0") or "0")
    cur_date_str = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    season_year = int(db.get_meta("season_year", "1908") or "1908")
    cur_date = date.fromisoformat(cur_date_str)

    days_advanced = 0
    matches_simulated = 0
    reports_delivered = 0
    pending_user_fixture: dict[str, Any] | None = None

    for _ in range(max_days):
        user_fx = db.query_one(
            """
            SELECT f.id, f.match_date, f.round_name, c.name AS comp_name,
                   hc.name AS home_name, ac.name AS away_name
            FROM fixtures f
            JOIN competitions c ON f.competition_id = c.id
            JOIN clubs hc ON f.home_club_id = hc.id
            JOIN clubs ac ON f.away_club_id = ac.id
            WHERE f.match_date = ? AND f.played = 0 AND (f.home_club_id = ? OR f.away_club_id = ?)
            LIMIT 1
            """,
            (cur_date.isoformat(), user_club_id, user_club_id),
        )
        if user_fx:
            pending_user_fixture = user_fx
            break

        todays_fx = db.query_all("SELECT id FROM fixtures WHERE match_date = ? AND played = 0", (cur_date.isoformat(),))
        for fx in todays_fx:
            quick_simulate_fixture(db, fx["id"], user_club_id=user_club_id)
            matches_simulated += 1
        if todays_fx:
            _advance_knockout_cups(db, season_year, cur_date)

        cur_date = cur_date + timedelta(days=1)
        days_advanced += 1

        # Deliver 1908 postal scout reports, daily injury rehab & any expired loans!
        reports_delivered += process_arriving_scout_reports(db, cur_date.isoformat())
        _daily_injury_rehabilitation(db, user_club_id, cur_date.isoformat())
        process_expired_loans(db, user_club_id, cur_date.isoformat())

        if cur_date.weekday() == 0:
            _weekly_training_and_academy_growth(db, user_club_id, cur_date.isoformat())
            if user_club_id:
                run_delegated_staff_tasks(db, user_club_id, cur_date.isoformat())
                run_ai_club_transfer_activity(db, user_club_id, cur_date.isoformat())

        if user_club_id:
            _check_1908_players_union_event(db, user_club_id, cur_date)

        if cur_date.month == 3 and cur_date.day == 15:
            generate_annual_u15_intake(db, season_year, user_club_id=user_club_id)

        if cur_date.month == 6 and cur_date.day == 15:
            season_year = _rollover_season(db, season_year, user_club_id)
            cur_date = date(season_year, 7, 15)
            db.set_meta("current_date", cur_date.isoformat(), commit=True)
            break

        db.set_meta("current_date", cur_date.isoformat(), commit=False)

        # Director of Football mode: if matchday_tactics is delegated to assistant, auto-play user match!
        user_fx_next = db.query_one(
            """
            SELECT f.id, f.match_date, f.round_name, c.name AS comp_name,
                   hc.name AS home_name, ac.name AS away_name
            FROM fixtures f
            JOIN competitions c ON f.competition_id = c.id
            JOIN clubs hc ON f.home_club_id = hc.id
            JOIN clubs ac ON f.away_club_id = ac.id
            WHERE f.match_date = ? AND f.played = 0 AND (f.home_club_id = ? OR f.away_club_id = ?)
            LIMIT 1
            """,
            (cur_date.isoformat(), user_club_id, user_club_id),
        )
        if user_fx_next:
            deleg = get_delegation(db)
            if deleg.get("matchday_tactics") == "assistant":
                quick_simulate_fixture(db, user_fx_next["id"], user_club_id=user_club_id)
                matches_simulated += 1
            else:
                pending_user_fixture = user_fx_next
                break

    db.conn.commit()
    return {
        "current_date": cur_date.isoformat(),
        "season_year": season_year,
        "days_advanced": days_advanced,
        "matches_simulated": matches_simulated,
        "reports_delivered": reports_delivered,
        "pending_user_fixture": pending_user_fixture,
    }
