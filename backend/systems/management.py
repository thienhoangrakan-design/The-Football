"""Management systems: 1908 Blind Scouting (Train Travel), Haggling Negotiations, Offer-to-Clubs, Union Strikes & Data Hub."""
from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from typing import Any

from backend.constants import ALL_ATTRS, CONTRACT_PERKS
from backend.db.database import Database
from backend.systems.ai_clubs import calculate_contextual_valuation
from backend.systems.interviews import create_signing_unveiling_interview


def is_player_scouted(db: Database, user_club_id: int, player: dict[str, Any]) -> bool:
    if player.get("club_id") == user_club_id:
        return True
    row = db.query_one("SELECT 1 FROM scouted_players WHERE player_id = ?", (player["id"],))
    return row is not None


def mask_player_if_unscouted(player: dict[str, Any], scouted: bool) -> dict[str, Any]:
    """1908 Blind Scouting fog-of-war: obscure exact 1-100 ratings into ranges until scout reports by post."""
    out = dict(player)
    out["is_scouted"] = scouted
    if scouted:
        return out
    seed = int(hashlib.md5(f"scout_{player['id']}".encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    masked: dict[str, str] = {}
    for a in ALL_ATTRS:
        if a in out and isinstance(out[a], int):
            lo = max(1, out[a] - rng.randint(6, 13))
            hi = min(100, out[a] + rng.randint(6, 13))
            masked[a] = f"{lo}-{hi}"
    out["masked_attrs"] = masked
    out["ca_display"] = f"{max(40, out['ca'] - 12)}-{min(200, out['ca'] + 12)}"
    out["pa_display"] = "Unscouted (?)"
    return out


def dispatch_scout_mission(db: Database, user_club_id: int, player_id: int) -> dict[str, Any]:
    """1908 Blind Scouting: Buy a steam train / ferry ticket, wait days for travel & postal scouting letter."""
    user_club = db.query_one(
        "SELECT c.*, n.code AS nation_code FROM clubs c JOIN nations n ON c.nation_id = n.id WHERE c.id = ?",
        (user_club_id,),
    )
    player = db.query_one(
        """
        SELECT p.*, c.name AS club_name, c.city AS club_city, n.code AS club_nation_code
        FROM players p
        LEFT JOIN clubs c ON p.club_id = c.id
        LEFT JOIN nations n ON c.nation_id = n.id
        WHERE p.id = ?
        """,
        (player_id,),
    )
    if not user_club or not player:
        raise ValueError("Club or player not found.")
    if is_player_scouted(db, user_club_id, player):
        return {"ok": True, "already_scouted": True, "message": "Player is already fully scouted!"}

    existing = db.query_one(
        "SELECT * FROM scout_assignments WHERE player_id = ? AND status = 'in_transit'", (player_id,)
    )
    if existing:
        return {
            "ok": True,
            "in_transit": True,
            "arrival_date": existing["arrival_date"],
            "message": f"Scout is already en route by {existing['transport_mode']} — report arrives {existing['arrival_date']}.",
        }

    same_nation = player.get("club_nation_code") == user_club.get("nation_code")
    rng = random.Random(player_id * 37)
    if same_nation:
        days = rng.randint(4, 7)
        cost = rng.randint(600, 1400)
        transport = "Steam Train & Royal Mail"
    else:
        days = rng.randint(8, 14)
        cost = rng.randint(2400, 4800)
        transport = "Channel Ferry & Continental Express Rail"

    cur_date_str = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    arrival = (date.fromisoformat(cur_date_str) + timedelta(days=days)).isoformat()

    db.execute("UPDATE clubs SET balance = balance - ? WHERE id = ?", (cost, user_club_id), commit=False)
    aid = db.execute(
        """
        INSERT INTO scout_assignments (player_id, dispatched_date, arrival_date, travel_cost, transport_mode, status)
        VALUES (?, ?, ?, ?, ?, 'in_transit')
        """,
        (player_id, cur_date_str, arrival, cost, transport),
        commit=False,
    )
    db.add_inbox(
        msg_date=cur_date_str,
        sender="Chief Scout",
        subject=f"Scout Dispatched: {player['first_name']} {player['last_name']} ({transport})",
        body=(
            f"Our scout has boarded the {transport} to {player.get('club_city') or 'the continent'} "
            f"to watch {player['first_name']} {player['last_name']} ({player.get('club_name') or 'Free Agent'}) in person.\n\n"
            f"Travel Expense: £{cost:,}\n"
            f"Estimated Postal Report Arrival: {arrival} ({days} days)."
        ),
        category="scouting",
        related_id=player_id,
        commit=False,
    )
    db.conn.commit()
    return {
        "ok": True,
        "assignment_id": aid,
        "arrival_date": arrival,
        "days": days,
        "cost": cost,
        "transport": transport,
        "message": f"Scout dispatched via {transport} (£{cost:,}). Postal report due {arrival} ({days} days).",
    }


def process_arriving_scout_reports(db: Database, cur_date_str: str) -> int:
    """Deliver completed 1908 postal scout reports to Inbox and unlock exact 1-100 ratings."""
    due = db.query_all(
        """
        SELECT sa.*, p.first_name, p.last_name, p.primary_position, p.age, p.ca, p.pa,
               p.press_report, p.unique_skills_json, c.name AS club_name
        FROM scout_assignments sa
        JOIN players p ON sa.player_id = p.id
        LEFT JOIN clubs c ON p.club_id = c.id
        WHERE sa.status = 'in_transit' AND sa.arrival_date <= ?
        """,
        (cur_date_str,),
    )
    for row in due:
        skills = json.loads(row.get("unique_skills_json") or "[]")
        skill_line = f"\nUnique Skills Observed: {', '.join(skills)}" if skills else ""
        report = (
            f"Handwritten Report Received via {row['transport_mode']}:\n\n"
            f"Player: {row['first_name']} {row['last_name']} ({row['primary_position']}, Age {row['age']}) — {row['club_name'] or 'Free Agent'}\n"
            f"Verified Ability: CA {row['ca']} / Potential PA {row['pa']}{skill_line}\n\n"
            f"{row['press_report']}\n\n"
            f"Full 1–100 attribute breakdown is now unlocked in the player's profile."
        )
        db.execute(
            "UPDATE scout_assignments SET status = 'completed', report_text = ? WHERE id = ?",
            (report, row["id"]),
            commit=False,
        )
        db.execute(
            "INSERT OR REPLACE INTO scouted_players (player_id, scouted_date, knowledge_level) VALUES (?, ?, 100)",
            (row["player_id"], cur_date_str),
            commit=False,
        )
        db.add_inbox(
            msg_date=cur_date_str,
            sender="Chief Scout (Postal Letter)",
            subject=f"Scout Report Arrived: {row['first_name']} {row['last_name']} (CA {row['ca']} / PA {row['pa']})",
            body=report,
            category="scouting",
            related_id=row["player_id"],
            commit=False,
        )
    return len(due)


def promote_or_move_player(db: Database, user_club_id: int, player_id: int, target_status: str) -> dict[str, Any]:
    if target_status not in ("senior", "u18", "u15"):
        raise ValueError("Invalid target squad status.")
    p = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ?", (player_id, user_club_id))
    if not p:
        raise ValueError("Player not found in your club.")
    if target_status == "u15" and p["age"] > 15:
        raise ValueError("Players older than 15 cannot be placed in the U15 Academy.")
    if target_status == "u18" and p["age"] > 18:
        raise ValueError("Players older than 18 cannot be placed in the U18 squad.")

    db.execute("UPDATE players SET squad_status = ? WHERE id = ?", (target_status, player_id))
    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    if target_status == "senior" and p["squad_status"] in ("u15", "u18"):
        db.add_inbox(
            msg_date=cur_date,
            sender="Head of Youth Development",
            subject=f"Academy Promotion: {p['first_name']} {p['last_name']}",
            body=(
                f"{p['first_name']} {p['last_name']} (Age {p['age']}, {p['primary_position']}) has been fast-tracked "
                f"from {p['squad_status'].upper()} to the Senior First Team!"
            ),
            category="academy",
        )
    return {"player_id": player_id, "squad_status": target_status}


def set_player_training_focus(db: Database, user_club_id: int, player_id: int, focus: str) -> dict[str, Any]:
    p = db.query_one("SELECT id FROM players WHERE id = ? AND club_id = ?", (player_id, user_club_id))
    if not p:
        raise ValueError("Player not found in your club.")
    db.execute("UPDATE players SET training_focus = ? WHERE id = ?", (focus, player_id))
    return {"player_id": player_id, "training_focus": focus}


def release_retained_player(db: Database, user_club_id: int, player_id: int) -> dict[str, Any]:
    """Pre-Bosman Retain & Transfer: Explicitly release registration rights so player becomes a Free Agent."""
    p = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ?", (player_id, user_club_id))
    if not p:
        raise ValueError("Player not found in your club.")
    db.execute(
        "UPDATE players SET club_id = NULL, squad_status = 'free_agent', retained_status = 'released', on_strike = 0 WHERE id = ?",
        (player_id,),
    )
    return {"ok": True, "message": f"Registration released — {p['first_name']} {p['last_name']} is now a Free Agent."}


def resolve_union_strike(db: Database, user_club_id: int, action: str) -> dict[str, Any]:
    """Handle 1908 Players' Union strike directly from the Union bar."""
    strikers = db.query_all("SELECT id, wage FROM players WHERE club_id = ? AND on_strike = 1", (user_club_id,))
    cur_u = int(db.get_meta("union_tension", "48") or "48")
    if action == "concede":
        bonus_cost = len(strikers) * 150_000
        db.execute("UPDATE players SET on_strike = 0, wage = CAST(wage * 1.15 AS INTEGER), morale = MIN(100, morale + 12) WHERE club_id = ? AND on_strike = 1", (user_club_id,), commit=False)
        db.execute("UPDATE clubs SET balance = balance - ?, board_confidence = MAX(10, board_confidence - 3) WHERE id = ?", (bonus_cost, user_club_id), commit=False)
        db.set_meta("union_tension", max(5, cur_u - 22), commit=False)
        db.conn.commit()
        return {"ok": True, "message": f"Agreed wage concessions with the Players' Union (£{bonus_cost:,} bonus). All {len(strikers)} striking player(s) return to training!"}
    else:
        db.execute("UPDATE players SET morale = MAX(15, morale - 8) WHERE club_id = ? AND on_strike = 1", (user_club_id,), commit=False)
        db.execute("UPDATE clubs SET board_confidence = MIN(100, board_confidence + 4) WHERE id = ?", (user_club_id,), commit=False)
        db.set_meta("union_tension", min(100, cur_u + 10), commit=False)
        db.conn.commit()
        return {"ok": True, "message": "Stood firm with the League Directors. Board confidence rises, but Union tension escalates!"}


# ============================================================
# MULTI-ROUND TRANSFER NEGOTIATION (HAGGLING / ÉP GIÁ) & SELLING
# ============================================================
def _calc_asking_price(db: Database, player: dict[str, Any], cur_date: str) -> dict[str, Any]:
    seller = db.query_one("SELECT * FROM clubs WHERE id = ?", (player["club_id"],)) if player.get("club_id") else None
    return calculate_contextual_valuation(db, player, seller, cur_date)


def _calc_desired_wage(player: dict[str, Any]) -> int:
    if player["squad_status"] == "u15":
        return max(1_000, int(player["pa"] * 18))
    return int(round(max(player["wage"] * 1.18, (player["ca"] ** 2.1) * 1.4) / 250) * 250)


def start_buy_negotiation(
    db: Database,
    buying_club_id: int,
    player_id: int,
    fee: int,
    sell_on_pct: int = 0,
    installments: int = 0,
) -> dict[str, Any]:
    buyer = db.query_one("SELECT * FROM clubs WHERE id = ?", (buying_club_id,))
    player = db.query_one(
        "SELECT p.*, c.name AS club_name, c.reputation AS club_rep FROM players p LEFT JOIN clubs c ON p.club_id = c.id WHERE p.id = ?",
        (player_id,),
    )
    if not buyer or not player:
        raise ValueError("Club or player not found.")
    if player["club_id"] == buying_club_id:
        raise ValueError("Player already plays for your club.")

    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    if player["club_id"] is None and player.get("retained_status") == "released":
        target_fee, val_factors = 0, ["Free Agent (Released Registration)"]
    else:
        val_info = _calc_asking_price(db, player, cur_date)
        target_fee, val_factors = val_info["asking_price"], val_info["factors"]

    target_wage = _calc_desired_wage(player)
    agent_fee = int(max(25_000, target_fee * 0.05 + target_wage * 2))
    stage = "agent" if target_fee == 0 else "club"
    history = [f"Market Context: {', '.join(val_factors)} → Valuation: £{target_fee:,}."]

    neg_id = db.execute(
        """
        INSERT INTO negotiations (
            player_id, buying_club_id, selling_club_id, direction, stage,
            current_fee, target_fee, sell_on_pct, installments,
            current_wage, target_wage, agent_fee, contract_years,
            signing_bonus, goal_bonus, appearance_bonus, perks_json,
            patience, round_num, history_json, created_date
        ) VALUES (?, ?, ?, 'buy', ?, ?, ?, ?, ?, ?, ?, ?, 3, 0, 0, 0, '[]', 100, 1, ?, ?)
        """,
        (
            player_id, buying_club_id, player["club_id"], stage,
            fee, target_fee, sell_on_pct, installments,
            target_wage, target_wage, agent_fee, json.dumps(history), cur_date,
        ),
    )
    if stage == "club":
        return counter_negotiation(db, buying_club_id, neg_id, fee=fee, sell_on_pct=sell_on_pct, installments=installments)
    return get_negotiation_detail(db, neg_id)


def counter_negotiation(
    db: Database,
    user_club_id: int,
    neg_id: int,
    fee: int | None = None,
    sell_on_pct: int | None = None,
    installments: int | None = None,
    wage_offer: int | None = None,
    agent_fee: int | None = None,
    contract_years: int | None = None,
    signing_bonus: int | None = None,
    goal_bonus: int | None = None,
    appearance_bonus: int | None = None,
    perks: list[str] | None = None,
) -> dict[str, Any]:
    neg = db.query_one("SELECT * FROM negotiations WHERE id = ?", (neg_id,))
    if not neg:
        raise ValueError("Negotiation not found.")
    if neg["stage"] in ("completed", "collapsed"):
        return get_negotiation_detail(db, neg_id)

    player = db.query_one("SELECT * FROM players WHERE id = ?", (neg["player_id"],))
    buyer = db.query_one("SELECT * FROM clubs WHERE id = ?", (neg["buying_club_id"],))
    seller = db.query_one("SELECT * FROM clubs WHERE id = ?", (neg["selling_club_id"],)) if neg["selling_club_id"] else None
    assert player and buyer

    history = json.loads(neg["history_json"] or "[]")
    patience = neg["patience"]
    stage = neg["stage"]
    round_num = neg["round_num"]
    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"

    # CASE A: SELLING PLAYER TO AI CLUB (User is selling_club_id — haggling price UP!)
    if neg["direction"] == "sell":
        ask_fee = int(fee if fee is not None else neg["current_fee"])
        max_ai_willing = int(neg["target_fee"] * 1.18)
        history.append(f"Round {round_num} — You demanded £{ask_fee:,}.")
        if ask_fee <= neg["current_fee"]:
            # User accepted current AI offer!
            return _finalize_transfer(db, neg, player, buyer, seller, ask_fee, neg["target_wage"], neg["agent_fee"], history, cur_date, user_club_id)
        elif ask_fee <= max_ai_willing:
            # AI meets halfway or accepts!
            if ask_fee <= int(neg["target_fee"] * 1.07):
                history.append(f"{buyer['name']} ACCEPTED your £{ask_fee:,} counter-demand!")
                return _finalize_transfer(db, neg, player, buyer, seller, ask_fee, neg["target_wage"], neg["agent_fee"], history, cur_date, user_club_id)
            else:
                new_ai_offer = int(round(((neg["current_fee"] + ask_fee) / 2.0) / 25_000) * 25_000)
                patience = max(0, patience - 24)
                history.append(f"{buyer['name']} countered with £{new_ai_offer:,} (Patience: {patience}%).")
                db.execute(
                    "UPDATE negotiations SET current_fee = ?, patience = ?, round_num = ?, history_json = ? WHERE id = ?",
                    (new_ai_offer, patience, round_num + 1, json.dumps(history), neg_id),
                )
        else:
            patience = max(0, patience - 45)
            if patience <= 0:
                stage = "collapsed"
                history.append(f"{buyer['name']} walked away — your £{ask_fee:,} demand was too high!")
            else:
                bump = int(round((neg["current_fee"] * 1.06) / 25_000) * 25_000)
                history.append(f"{buyer['name']} rejected £{ask_fee:,} as unrealistic, raising their final bid to £{bump:,}.")
                db.execute("UPDATE negotiations SET current_fee = ? WHERE id = ?", (bump, neg_id), commit=False)
            db.execute(
                "UPDATE negotiations SET stage = ?, patience = ?, round_num = ?, history_json = ? WHERE id = ?",
                (stage, patience, round_num + 1, json.dumps(history), neg_id),
            )
        return get_negotiation_detail(db, neg_id)

    # CASE B: BUYING PLAYER — STAGE 1 (CLUB FEE HAGGLING / ÉP GIÁ)
    if stage == "club":
        bid = max(0, int(fee if fee is not None else neg["current_fee"]))
        so = max(0, min(40, int(sell_on_pct if sell_on_pct is not None else neg["sell_on_pct"])))
        inst = max(0, int(installments if installments is not None else neg["installments"]))
        effective_total = int((bid + inst * 0.90) * (1.0 + so * 0.008))
        target = neg["target_fee"]

        history.append(f"Round {round_num} — Your Offer: £{bid:,} upfront + £{inst:,} installments ({so}% sell-on).")
        if bid > buyer["transfer_budget"]:
            history.append(f"Board warning: £{bid:,} upfront exceeds your £{buyer['transfer_budget']:,} transfer budget!")
            db.execute("UPDATE negotiations SET history_json = ? WHERE id = ?", (json.dumps(history), neg_id))
            return get_negotiation_detail(db, neg_id)

        ratio = effective_total / max(1, target)
        if ratio >= 0.94:
            # Club accepts! Move to Agent Stage
            stage = "agent"
            patience = 100
            history.append(
                f"{seller['name'] if seller else 'Club'} ACCEPTED your fee (£{bid:,} + £{inst:,} inst, {so}% sell-on)! "
                f"Proceed to Agent Contract Talks (Desired wage: £{neg['target_wage']:,}/wk)."
            )
            db.execute(
                """
                UPDATE negotiations
                SET stage = 'agent', current_fee = ?, sell_on_pct = ?, installments = ?,
                    patience = 100, round_num = ?, history_json = ?
                WHERE id = ?
                """,
                (bid, so, inst, round_num + 1, json.dumps(history), neg_id),
            )
        elif ratio >= 0.65:
            # Haggling works! Seller softens target slightly based on your persistence
            softened = int(round((target * 0.95) / 25_000) * 25_000)
            patience = max(0, patience - (18 if ratio >= 0.80 else 30))
            if patience <= 0:
                stage = "collapsed"
                history.append(f"{seller['name'] if seller else 'Club'} lost patience and ended negotiations!")
            else:
                history.append(
                    f"{seller['name'] if seller else 'Club'} rejected £{bid:,} — COUNTER-OFFER: £{softened:,} (Patience: {patience}%)."
                )
            db.execute(
                """
                UPDATE negotiations
                SET stage = ?, current_fee = ?, target_fee = ?, sell_on_pct = ?, installments = ?,
                    patience = ?, round_num = ?, history_json = ?
                WHERE id = ?
                """,
                (stage, bid, softened, so, inst, patience, round_num + 1, json.dumps(history), neg_id),
            )
        else:
            # Insulting lowball drains patience rapidly
            patience = max(0, patience - 48)
            if patience <= 0:
                stage = "collapsed"
                history.append(f"{seller['name'] if seller else 'Club'} slammed the door on your insulting £{bid:,} offer!")
            else:
                history.append(
                    f"{seller['name'] if seller else 'Club'} is offended by £{bid:,}! They demand £{target:,} (Patience: {patience}%)."
                )
            db.execute(
                "UPDATE negotiations SET stage = ?, current_fee = ?, patience = ?, round_num = ?, history_json = ? WHERE id = ?",
                (stage, bid, patience, round_num + 1, json.dumps(history), neg_id),
            )
        return get_negotiation_detail(db, neg_id)

    # CASE C: BUYING PLAYER — STAGE 2 (AGENT CONTRACT: DURATION + BONUSES + SUPPORT PERKS — NO PLAYING TIME PROMISE)
    if stage == "agent":
        w_offer = max(500, int(wage_offer if wage_offer is not None else neg["current_wage"]))
        a_fee = max(0, int(agent_fee if agent_fee is not None else neg["agent_fee"]))
        c_years = max(1, min(5, int(contract_years if contract_years is not None else neg.get("contract_years", 3))))
        s_bonus = max(0, int(signing_bonus if signing_bonus is not None else neg.get("signing_bonus", 0)))
        g_bonus = max(0, int(goal_bonus if goal_bonus is not None else neg.get("goal_bonus", 0)))
        app_bonus = max(0, int(appearance_bonus if appearance_bonus is not None else neg.get("appearance_bonus", 0)))
        chosen_perks = perks if perks is not None else json.loads(neg.get("perks_json") or "[]")

        perk_map = {pk["id"]: pk for pk in CONTRACT_PERKS}
        perk_discount = sum(perk_map[pid]["wage_discount"] for pid in chosen_perks if pid in perk_map)
        perk_cost = sum(perk_map[pid]["cost"] for pid in chosen_perks if pid in perk_map)
        perk_morale = sum(perk_map[pid]["morale_bonus"] for pid in chosen_perks if pid in perk_map)
        perk_names = [perk_map[pid]["label"] for pid in chosen_perks if pid in perk_map]

        target_w = neg["target_wage"]
        # Bonuses & support perks (like Club House / Family Rail Pass) reduce required base weekly wage!
        bonus_value = (s_bonus / max(52.0, c_years * 52.0)) + g_bonus * 0.25 + app_bonus * 0.55
        effective_req_wage = max(500.0, target_w * (1.0 - min(0.28, perk_discount)) - bonus_value)

        perk_str = f", Perks: {', '.join(perk_names)}" if perk_names else ""
        history.append(
            f"Contract Round {round_num} — {c_years}yr deal, £{w_offer:,}/wk, Signing £{s_bonus:,}, "
            f"Goal £{g_bonus:,}, App £{app_bonus:,}, Agent £{a_fee:,}{perk_str}."
        )

        total_upfront = neg["current_fee"] + a_fee + s_bonus + perk_cost
        if w_offer >= effective_req_wage * 0.93:
            if total_upfront > buyer["transfer_budget"]:
                history.append(f"Insufficient transfer budget! Need £{total_upfront:,} upfront (incl. bonuses/perks), have £{buyer['transfer_budget']:,}.")
                db.execute("UPDATE negotiations SET history_json = ? WHERE id = ?", (json.dumps(history), neg_id))
                return get_negotiation_detail(db, neg_id)
            history.append(f"Agent & {player['first_name']} {player['last_name']} SIGNED the {c_years}-year contract (£{w_offer:,}/wk)!")
            db.execute(
                """
                UPDATE negotiations
                SET contract_years = ?, signing_bonus = ?, goal_bonus = ?, appearance_bonus = ?, perks_json = ?
                WHERE id = ?
                """,
                (c_years, s_bonus, g_bonus, app_bonus, json.dumps(chosen_perks), neg_id),
                commit=False,
            )
            return _finalize_transfer(
                db, neg, player, buyer, seller, neg["current_fee"], w_offer, a_fee + s_bonus + perk_cost,
                history, cur_date, user_club_id,
                contract_years=c_years, goal_bonus=g_bonus, app_bonus=app_bonus,
                perks=chosen_perks, perk_morale=perk_morale,
            )
        else:
            patience = max(0, patience - (22 if w_offer >= effective_req_wage * 0.80 else 40))
            new_tw = int(round((target_w * 0.96) / 250) * 250)
            if patience <= 0:
                stage = "collapsed"
                history.append("The Agent walked out of contract talks — transfer collapsed!")
            else:
                history.append(f"Agent rejected £{w_offer:,}/wk — COUNTER-DEMAND: £{new_tw:,}/wk (or add bonuses/club house perks) [Patience: {patience}%].")
            db.execute(
                """
                UPDATE negotiations
                SET stage = ?, current_wage = ?, target_wage = ?, agent_fee = ?,
                    contract_years = ?, signing_bonus = ?, goal_bonus = ?, appearance_bonus = ?,
                    perks_json = ?, patience = ?, round_num = ?, history_json = ?
                WHERE id = ?
                """,
                (stage, w_offer, new_tw, a_fee, c_years, s_bonus, g_bonus, app_bonus,
                 json.dumps(chosen_perks), patience, round_num + 1, json.dumps(history), neg_id),
            )
        return get_negotiation_detail(db, neg_id)

    return get_negotiation_detail(db, neg_id)


def _finalize_transfer(
    db: Database,
    neg: dict[str, Any],
    player: dict[str, Any],
    buyer: dict[str, Any],
    seller: dict[str, Any] | None,
    fee: int,
    wage: int,
    extra_upfront_cost: int,
    history: list[str],
    cur_date: str,
    user_club_id: int,
    contract_years: int = 3,
    goal_bonus: int = 0,
    app_bonus: int = 0,
    perks: list[str] | None = None,
    perk_morale: int = 0,
) -> dict[str, Any]:
    new_status = "u15" if player["age"] <= 15 else ("u18" if player["age"] <= 17 and player["ca"] < 122 else "senior")
    perks_list = perks or []
    start_chem = 68 if "language_tutor" in perks_list else 58  # Brand-new signings need time to gel!
    start_morale = min(98, 82 + perk_morale)
    db.execute(
        """
        UPDATE players
        SET club_id = ?, squad_status = ?, wage = ?, morale = ?,
            team_chemistry = ?, tactical_familiarity = 62,
            contract_perks_json = ?, goal_bonus = ?, appearance_bonus = ?,
            retained_status = 'contracted', on_strike = 0, transfer_listed = 0, asking_price = 0,
            contract_expiry = ?
        WHERE id = ?
        """,
        (buyer["id"], new_status, wage, start_morale, start_chem, json.dumps(perks_list), goal_bonus, app_bonus,
         f"{int(cur_date[:4]) + contract_years}-06-30", player["id"]),
        commit=False,
    )
    db.execute(
        "UPDATE clubs SET balance = balance - ?, transfer_budget = MAX(0, transfer_budget - ?) WHERE id = ?",
        (fee + extra_upfront_cost, fee + extra_upfront_cost, buyer["id"]),
        commit=False,
    )
    if seller:
        db.execute(
            "UPDATE clubs SET balance = balance + ?, transfer_budget = transfer_budget + ? WHERE id = ?",
            (fee, int(fee * 0.80), seller["id"]),
            commit=False,
        )
    db.execute(
        "UPDATE negotiations SET stage = 'completed', current_fee = ?, current_wage = ?, agent_fee = ?, history_json = ? WHERE id = ?",
        (fee, wage, extra_upfront_cost, json.dumps(history), neg["id"]),
        commit=False,
    )
    db.add_inbox(
        msg_date=cur_date,
        sender="Director of Football",
        subject=f"Transfer Completed: {player['first_name']} {player['last_name']} → {buyer['name']}",
        body=(
            f"Deal confirmed! {player['first_name']} {player['last_name']} ({player['primary_position']}, Age {player['age']}) "
            f"signed a {contract_years}-year contract with {buyer['name']} for £{fee:,} (Fees/Perks: £{extra_upfront_cost:,}) on £{wage:,}/wk."
        ),
        category="transfer",
        related_id=player["id"],
        commit=False,
    )
    if buyer["id"] == user_club_id:
        create_signing_unveiling_interview(db, cur_date, buyer["name"], player, fee, commit=False)

    db.conn.commit()
    return get_negotiation_detail(db, neg["id"])


def offer_player_to_clubs(db: Database, user_club_id: int, player_id: int, asking_price: int) -> dict[str, Any]:
    """Transfer-list & offer one of your players to rival clubs, generating real incoming AI bids to accept/haggle!"""
    player = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ?", (player_id, user_club_id))
    if not player:
        raise ValueError("Player not found in your club.")

    ask = max(50_000, int(asking_price))
    db.execute("UPDATE players SET transfer_listed = 1, asking_price = ? WHERE id = ?", (ask, player_id), commit=False)
    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"

    # Find up to 3 interested AI clubs that can afford around the player's market value
    val = max(100_000, int(player["market_value"]))
    interested = db.query_all(
        """
        SELECT id, name, transfer_budget, reputation
        FROM clubs
        WHERE id != ? AND transfer_budget >= ?
        ORDER BY ABS(reputation - ?) ASC
        LIMIT 8
        """,
        (user_club_id, int(min(val, ask) * 0.7), max(125, player["ca"] + 5)),
    )
    rng = random.Random(player_id * 101 + ask)
    rng.shuffle(interested)

    created_offers = []
    for ai_club in interested[:3]:
        # Skip if asking price is wildly above 1.65x market value
        if ask > int(val * 1.65):
            continue
        ai_val = int(round((val * rng.uniform(0.82, 1.08)) / 25_000) * 25_000)
        opening_bid = min(ask, ai_val, ai_club["transfer_budget"])
        opening_bid = max(50_000, int(round(opening_bid / 25_000) * 25_000))
        hist = [f"{ai_club['name']} submitted a transfer offer of £{opening_bid:,} for {player['first_name']} {player['last_name']}."]
        nid = db.execute(
            """
            INSERT INTO negotiations (
                player_id, buying_club_id, selling_club_id, direction, stage,
                current_fee, target_fee, current_wage, target_wage, agent_fee,
                patience, round_num, history_json, created_date
            ) VALUES (?, ?, ?, 'sell', 'club', ?, ?, ?, ?, 0, 100, 1, ?, ?)
            """,
            (player_id, ai_club["id"], user_club_id, opening_bid, ai_val, player["wage"], player["wage"], json.dumps(hist), cur_date),
            commit=False,
        )
        created_offers.append({"negotiation_id": nid, "club_name": ai_club["name"], "bid": opening_bid})

    if created_offers:
        lines = [f"- {o['club_name']}: £{o['bid']:,}" for o in created_offers]
        db.add_inbox(
            msg_date=cur_date,
            sender="Director of Football",
            subject=f"Incoming Bids for {player['first_name']} {player['last_name']} ({len(created_offers)} Club(s))",
            body=(
                f"Following your offer to clubs (Asking £{ask:,}), {len(created_offers)} club(s) submitted bids:\n\n"
                + "\n".join(lines)
                + "\n\nOpen the Transfer Room to Accept, Reject, or Counter-Negotiate (haggle higher)!"
            ),
            category="transfer",
            related_id=player_id,
            commit=False,
        )
    db.conn.commit()
    return {
        "ok": True,
        "asking_price": ask,
        "offers": created_offers,
        "message": (
            f"Received {len(created_offers)} incoming offer(s)!"
            if created_offers
            else f"Player offered at £{ask:,}, but no clubs matched that valuation yet — try lowering the asking price."
        ),
    }


def get_negotiation_detail(db: Database, neg_id: int) -> dict[str, Any]:
    row = db.query_one(
        """
        SELECT n.*, p.first_name, p.last_name, p.primary_position, p.age, p.ca, p.pa, p.market_value, p.retained_status,
               bc.name AS buyer_name, sc.name AS seller_name
        FROM negotiations n
        JOIN players p ON n.player_id = p.id
        JOIN clubs bc ON n.buying_club_id = bc.id
        LEFT JOIN clubs sc ON n.selling_club_id = sc.id
        WHERE n.id = ?
        """,
        (neg_id,),
    )
    if not row:
        raise ValueError("Negotiation not found")
    row["history"] = json.loads(row.get("history_json") or "[]")
    row["perks"] = json.loads(row.get("perks_json") or "[]")
    return row


def list_active_negotiations(db: Database, user_club_id: int) -> list[dict[str, Any]]:
    rows = db.query_all(
        """
        SELECT n.*, p.first_name, p.last_name, p.primary_position, p.age, p.ca, p.market_value,
               bc.name AS buyer_name, sc.name AS seller_name
        FROM negotiations n
        JOIN players p ON n.player_id = p.id
        JOIN clubs bc ON n.buying_club_id = bc.id
        LEFT JOIN clubs sc ON n.selling_club_id = sc.id
        WHERE n.buying_club_id = ? OR n.selling_club_id = ?
        ORDER BY CASE WHEN n.stage IN ('club', 'agent') THEN 0 ELSE 1 END, n.id DESC
        LIMIT 40
        """,
        (user_club_id, user_club_id),
    )
    for r in rows:
        r["history"] = json.loads(r.get("history_json") or "[]")
        r["perks"] = json.loads(r.get("perks_json") or "[]")
    return rows


def deliver_team_talk(db: Database, user_club_id: int, tone: str) -> dict[str, Any]:
    """Context-aware Dressing Room Team Talk referencing real recent streak & form."""
    ctx = json.loads(db.get_meta("manager_context_json", "{}") or "{}")
    ws = int(ctx.get("win_streak", 0))
    ls = int(ctx.get("loss_streak", 0))
    ub = int(ctx.get("unbeaten_streak", 0))
    if tone == "praise" and ls >= 2:
        delta, msg = -1, f"The dressing room looks puzzled — praising after {ls} straight defeats feels out of touch."
    elif tone == "aggressive" and ub >= 4:
        delta, msg = -3, f"Players resent the harsh words given their {ub}-match unbeaten run!"
    elif tone == "passionate":
        delta = 7 if ws >= 2 else 5
        msg = f"Your passionate address sparks fire in the room — building on your {ub}-match unbeaten run!" if ub >= 2 else "The squad looks inspired and ready to battle for every ball!"
    elif tone == "assertive":
        delta = 5 if ls >= 1 else 3
        msg = "Your sharp, focused message snaps the squad out of their recent slump." if ls >= 1 else "Your assertive standards keep complacency out of the dressing room."
    elif tone == "calm":
        delta, msg = 4, "Your composed authority settles nerves and sharpens concentration."
    else:
        delta, msg = 5, "Spirits soar across the dressing room following your encouraging praise."
    db.execute(
        "UPDATE players SET morale = MAX(20, MIN(100, morale + ?)) WHERE club_id = ? AND squad_status = 'senior'",
        (delta, user_club_id),
    )
    return {"tone": tone, "morale_delta": delta, "feedback": msg}


def get_data_hub_analytics(db: Database, club_id: int, season_year: int) -> dict[str, Any]:
    club_shots = db.query_all(
        """
        SELECT e.minute, e.x, e.y, e.xg, e.outcome, e.event_type,
               p.first_name || ' ' || p.last_name AS player_name, f.match_date
        FROM match_events e
        JOIN fixtures f ON e.fixture_id = f.id
        LEFT JOIN players p ON e.player_id = p.id
        WHERE e.club_id = ? AND f.season_year = ? AND e.event_type IN ('goal', 'shot')
        ORDER BY e.id DESC
        LIMIT 250
        """,
        (club_id, season_year),
    )
    recent_matches = db.query_all(
        """
        SELECT f.id, f.match_date, f.home_club_id, f.away_club_id, f.weather,
               hc.short_name AS home_short, ac.short_name AS away_short,
               f.home_goals, f.away_goals, f.home_xg, f.away_xg,
               f.home_shots, f.away_shots, f.home_possession, f.away_possession
        FROM fixtures f
        JOIN clubs hc ON f.home_club_id = hc.id
        JOIN clubs ac ON f.away_club_id = ac.id
        WHERE f.season_year = ? AND f.played = 1 AND (f.home_club_id = ? OR f.away_club_id = ?)
        ORDER BY f.match_date DESC, f.id DESC
        LIMIT 12
        """,
        (season_year, club_id, club_id),
    )
    trend = []
    for m in reversed(recent_matches):
        is_home = m["home_club_id"] == club_id
        trend.append({
            "date": m["match_date"],
            "opp": m["away_short"] if is_home else m["home_short"],
            "weather": m.get("weather", "Dry"),
            "gf": m["home_goals"] if is_home else m["away_goals"],
            "ga": m["away_goals"] if is_home else m["home_goals"],
            "xgf": round(m["home_xg"] if is_home else m["away_xg"], 2),
            "xga": round(m["away_xg"] if is_home else m["home_xg"], 2),
            "possession": m["home_possession"] if is_home else m["away_possession"],
        })

    squad = db.query_all(
        """
        SELECT id, first_name, last_name, primary_position, age, ca, pa, origin_pack,
               apps, goals, assists, xg_total, rating_sum,
               finishing, off_the_ball, long_shots,
               passing, vision, crossing, technique,
               dribbling, first_touch, flair,
               tackling, marking, positioning,
               pace, acceleration, stamina, strength,
               decisions, anticipation, composure, work_rate
        FROM players
        WHERE club_id = ? AND squad_status = 'senior'
        ORDER BY ca DESC
        LIMIT 18
        """,
        (club_id,),
    )
    radars = []
    for p in squad:
        avg_r = round(p["rating_sum"] / p["apps"], 2) if p["apps"] > 0 else 0.0
        # 1-100 attributes already average directly into 0-100 radar axes!
        radars.append({
            "id": p["id"],
            "name": f"{p['first_name']} {p['last_name']}",
            "pos": p["primary_position"],
            "age": p["age"],
            "ca": p["ca"],
            "pa": p["pa"],
            "origin_pack": p["origin_pack"],
            "apps": p["apps"],
            "goals": p["goals"],
            "assists": p["assists"],
            "xg": round(p["xg_total"], 2),
            "avg_rating": avg_r,
            "axes": {
                "Attacking": round((p["finishing"] + p["off_the_ball"] + p["long_shots"]) / 3.0),
                "Creativity": round((p["vision"] + p["flair"] + p["technique"]) / 3.0),
                "Passing": round((p["passing"] + p["first_touch"] + p["crossing"]) / 3.0),
                "Defending": round((p["tackling"] + p["marking"] + p["positioning"]) / 3.0),
                "Physical": round((p["pace"] + p["acceleration"] + p["stamina"] + p["strength"]) / 4.0),
                "Mental": round((p["decisions"] + p["anticipation"] + p["composure"] + p["work_rate"]) / 4.0),
            },
        })

    return {"shots": club_shots, "trend": trend, "player_radars": radars}
