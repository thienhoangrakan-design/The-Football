"""Squad-Building AI: Succession Planning, Tactical Philosophy Recruitment & Context-Aware Valuation."""
from __future__ import annotations

import json
import random
from typing import Any

from backend.db.database import Database
from backend.systems.tactics_fit import calculate_role_suitability


def calculate_contextual_valuation(
    db: Database, player: dict[str, Any], selling_club: dict[str, Any] | None, cur_date: str
) -> dict[str, Any]:
    """Dynamic context-aware valuation based on club finances, contract length, unhappiness, potential & market scarcity."""
    base_val = max(100_000, int(player["market_value"]))
    mult = 1.0
    factors: list[str] = []

    # 1. Potential & Age profile
    if player["age"] <= 21 and player["pa"] >= 165:
        mult *= 1.32
        factors.append("High-Potential Prospect (+32%)")
    elif player["age"] >= 31:
        mult *= 0.80
        factors.append("Veteran Age (-20%)")

    # 2. Contract remaining & Pre-Bosman Retain status
    exp_year = int(str(player.get("contract_expiry", "1911-06-30"))[:4])
    cur_year = int(cur_date[:4])
    years_left = exp_year - cur_year
    if player.get("retained_status") == "retained":
        mult *= 0.84
        factors.append("Retained Registration (-16%)")
    elif years_left <= 1:
        mult *= 0.88
        factors.append("Final Contract Year (-12%)")
    elif years_left >= 4:
        mult *= 1.12
        factors.append("Long-Term Contract (+12%)")

    # 3. Selling club financial pressure
    if selling_club:
        bal = int(selling_club.get("balance", 20_000_000))
        if bal < 10_000_000:
            mult *= 0.84
            factors.append("Club Financial Pressure (-16%)")
        elif bal > 120_000_000:
            mult *= 1.14
            factors.append("Wealthy Club Hold-Out (+14%)")

    # 4. Player morale / desire to leave / on strike
    if player.get("on_strike", 0) > 0:
        mult *= 0.82
        factors.append("Player On Strike (-18%)")
    elif player.get("morale", 72) < 52:
        mult *= 0.88
        factors.append("Player Unhappy (-12%)")

    # 5. Positional replacement scarcity (elite GK & ST are harder to replace)
    if player.get("primary_position") in ("ST", "GK") and player.get("ca", 100) >= 145:
        mult *= 1.10
        factors.append(f"Elite {player['primary_position']} Scarcity (+10%)")

    # 6. Form premium/discount
    form = int(player.get("form_score", 68))
    if form >= 82:
        mult *= 1.08
        factors.append("Red-Hot Form (+8%)")
    elif form <= 48:
        mult *= 0.90
        factors.append("Poor Recent Form (-10%)")

    asking = int(round((base_val * mult) / 25_000) * 25_000)
    if player.get("release_clause", 0) > 0:
        asking = min(asking, player["release_clause"])
    asking = max(75_000, asking)

    return {
        "asking_price": asking,
        "multiplier": round(mult, 2),
        "factors": factors or ["Standard Market Valuation"],
    }


def run_ai_club_transfer_activity(db: Database, user_club_id: int, cur_date: str) -> list[dict[str, Any]]:
    """Living World AI Transfers: Succession Planning (31+ starters) + Tactical Philosophy Fit (no hoarding!)."""
    month = int(cur_date[5:7])
    if month not in (7, 8, 1):  # Only active during Summer & Winter Transfer Windows
        return []

    rng = random.Random(hash(cur_date) & 0xFFFFFFFF)
    # Pick 4 financially active AI clubs to analyze their squad each week
    ai_clubs = db.query_all(
        """
        SELECT * FROM clubs
        WHERE id != ? AND transfer_budget >= 3000000
        ORDER BY reputation DESC
        LIMIT 45
        """,
        (user_club_id,),
    )
    rng.shuffle(ai_clubs)
    completed_deals: list[dict[str, Any]] = []

    for club in ai_clubs[:4]:
        tactic = json.loads(club["tactic_json"]) if club["tactic_json"] else {}
        slots = tactic.get("slots") or []
        if not slots:
            continue

        squad = db.query_all(
            "SELECT * FROM players WHERE club_id = ? AND squad_status = 'senior'", (club["id"],)
        )
        pos_counts: dict[str, int] = {}
        for p in squad:
            pos_counts[p["primary_position"]] = pos_counts.get(p["primary_position"], 0) + 1

        # Identify highest-priority positional need:
        # 1) Thin position (< 2 players) OR 2) Succession planning (best starter aged >= 31!)
        need_slot = None
        succession_mode = False
        for sl in slots:
            pos = sl["pos"]
            if pos_counts.get(pos, 0) >= 3:
                continue  # Anti-hoarding guard: never stockpile 3+ stars in one slot!
            at_pos = [p for p in squad if p["primary_position"] == pos]
            if len(at_pos) < 2:
                need_slot = sl
                break
            best_at_pos = max(at_pos, key=lambda x: x["ca"])
            if best_at_pos["age"] >= 31 and not any(p["age"] <= 23 and p["pa"] >= best_at_pos["ca"] - 5 for p in at_pos):
                need_slot = sl
                succession_mode = True
                break

        if not need_slot:
            continue

        target_pos = need_slot["pos"]
        target_role = need_slot.get("role", "Central Midfielder")
        target_duty = need_slot.get("duty", "Support")
        max_age = 24 if succession_mode else 28
        budget = club["transfer_budget"]

        candidates = db.query_all(
            """
            SELECT p.*, c.name AS club_name, c.balance AS seller_balance, c.reputation AS seller_rep
            FROM players p
            JOIN clubs c ON p.club_id = c.id
            WHERE p.club_id != ? AND p.club_id != ?
              AND p.primary_position = ?
              AND p.age BETWEEN 19 AND ?
              AND p.market_value <= ?
              AND p.ca >= ?
            ORDER BY p.pa DESC
            LIMIT 20
            """,
            (club["id"], user_club_id, target_pos, max_age, int(budget * 0.82), max(105, int(club["reputation"] * 0.72))),
        )
        if not candidates:
            continue

        # Score candidates by Tactical Philosophy & Role Suitability (NOT blind reputation/CA!)
        best_cand = None
        best_score = -1.0
        for cand in candidates:
            suit = calculate_role_suitability(cand, target_pos, target_role, target_duty)
            age_bonus = (25 - cand["age"]) * 1.4 if succession_mode else 0.0
            score = suit["fit_score"] * 1.3 + age_bonus + (cand["pa"] - cand["ca"]) * 0.2
            if score > best_score:
                best_score = score
                best_cand = cand

        if not best_cand:
            continue

        seller_stub = {"balance": best_cand["seller_balance"]}
        val_info = calculate_contextual_valuation(db, best_cand, seller_stub, cur_date)
        fee = val_info["asking_price"]
        if fee > budget:
            continue

        new_wage = max(best_cand["wage"], int(best_cand["wage"] * 1.15))
        db.execute(
            """
            UPDATE players
            SET club_id = ?, squad_status = 'senior', wage = ?, morale = 84,
                team_chemistry = 58, tactical_familiarity = 64,
                retained_status = 'contracted', contract_expiry = ?
            WHERE id = ?
            """,
            (club["id"], new_wage, f"{int(cur_date[:4]) + 4}-06-30", best_cand["id"]),
            commit=False,
        )
        db.execute("UPDATE clubs SET balance = balance - ?, transfer_budget = transfer_budget - ? WHERE id = ?", (fee, fee, club["id"]), commit=False)
        db.execute("UPDATE clubs SET balance = balance + ?, transfer_budget = transfer_budget + ? WHERE id = ?", (fee, int(fee * 0.8), best_cand["club_id"]), commit=False)

        reason = f"long-term successor at {target_pos}" if succession_mode else f"tactical fit ({target_role})"
        completed_deals.append({
            "player": f"{best_cand['first_name']} {best_cand['last_name']}",
            "from_club": best_cand["club_name"],
            "to_club": club["name"],
            "fee": fee,
            "reason": reason,
        })

    if completed_deals:
        lines = [
            f"- {d['player']}: {d['from_club']} → {d['to_club']} for £{d['fee']:,} ({d['reason']})"
            for d in completed_deals
        ]
        db.add_inbox(
            msg_date=cur_date,
            sender="European Transfer Wire",
            subject=f"Transfer Market Roundup ({len(completed_deals)} Completed Deals)",
            body="Rival clubs have been active in the transfer market:\n\n" + "\n".join(lines),
            category="transfer",
            commit=False,
        )
    return completed_deals
