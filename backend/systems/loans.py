"""Complete Loan System: Loan IN, Offer for Loan OUT, Recall, Option-to-Buy & Season-End Returns."""
from __future__ import annotations

import random
from typing import Any

from backend.db.database import Database


def request_loan_in(
    db: Database,
    borrowing_club_id: int,
    player_id: int,
    loan_fee: int = 0,
    wage_pct: int = 100,
    option_to_buy: int = 0,
    duration_seasons: int = 1,
) -> dict[str, Any]:
    """Request to borrow a player on loan from another club."""
    borrower = db.query_one("SELECT * FROM clubs WHERE id = ?", (borrowing_club_id,))
    player = db.query_one(
        """
        SELECT p.*, c.name AS club_name, c.reputation AS club_rep
        FROM players p LEFT JOIN clubs c ON p.club_id = c.id
        WHERE p.id = ?
        """,
        (player_id,),
    )
    if not borrower or not player:
        raise ValueError("Club or player not found.")
    if player["club_id"] == borrowing_club_id:
        raise ValueError("Player is already at your club.")
    if player["club_id"] is None:
        raise ValueError("Free agents cannot be loaned — sign them directly.")
    if player.get("parent_club_id"):
        raise ValueError("Player is already out on loan.")

    loan_fee = max(0, int(loan_fee))
    wage_pct = max(20, min(100, int(wage_pct)))
    option_to_buy = max(0, int(option_to_buy))
    duration_seasons = max(1, min(2, int(duration_seasons)))

    if loan_fee > borrower["transfer_budget"]:
        return {"accepted": False, "reason": f"Insufficient transfer budget for £{loan_fee:,} loan fee."}

    # Check if player is a top-6 key starter at his parent club (harder to loan!)
    top_6 = [
        r["id"] for r in db.query_all(
            "SELECT id FROM players WHERE club_id = ? AND squad_status = 'senior' ORDER BY ca DESC LIMIT 6",
            (player["club_id"],),
        )
    ]
    is_key_starter = player["id"] in top_6
    is_youth_or_fringe = (player["squad_status"] in ("u15", "u18") or player["age"] <= 22 or not is_key_starter)

    min_fee = int(player["market_value"] * (0.20 if is_key_starter else 0.04))
    min_wage_pct = 100 if is_key_starter else 50
    if player["squad_status"] in ("u15", "u18") and borrower["reputation"] >= 135:
        min_fee = 0
        min_wage_pct = 40

    if is_key_starter and loan_fee < min_fee:
        return {
            "accepted": False,
            "reason": f"{player['club_name']} consider {player['first_name']} {player['last_name']} a key first-team starter and rejected the loan (would require at least £{min_fee:,} loan fee + 100% wages).",
        }
    if wage_pct < min_wage_pct or loan_fee < min_fee:
        return {
            "accepted": False,
            "reason": f"{player['club_name']} rejected your loan terms. They expect at least £{min_fee:,} loan fee and {min_wage_pct}% wage coverage.",
        }
    if option_to_buy > 0 and option_to_buy < int(player["market_value"] * 1.15):
        return {
            "accepted": False,
            "reason": f"{player['club_name']} refused the £{option_to_buy:,} optional buy-out fee (minimum £{int(player['market_value'] * 1.15):,}).",
        }

    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    season_year = int(db.get_meta("season_year", "1908") or "1908")
    loan_expiry = f"{season_year + duration_seasons}-06-30"
    parent_id = player["club_id"]
    new_status = "u15" if player["age"] <= 15 else ("u18" if player["age"] <= 17 and player["ca"] < 120 else "senior")

    db.execute(
        """
        UPDATE players
        SET club_id = ?, parent_club_id = ?, squad_status = ?, loan_expiry = ?,
            loan_fee = ?, loan_wage_pct = ?, loan_option_to_buy = ?, loan_listed = 0,
            team_chemistry = 62, morale = MIN(100, morale + 6)
        WHERE id = ?
        """,
        (borrowing_club_id, parent_id, new_status, loan_expiry, loan_fee, wage_pct, option_to_buy, player_id),
        commit=False,
    )
    if loan_fee > 0:
        db.execute("UPDATE clubs SET balance = balance - ?, transfer_budget = MAX(0, transfer_budget - ?) WHERE id = ?", (loan_fee, loan_fee, borrowing_club_id), commit=False)
        db.execute("UPDATE clubs SET balance = balance + ?, transfer_budget = transfer_budget + ? WHERE id = ?", (loan_fee, int(loan_fee * 0.8), parent_id), commit=False)

    opt_txt = f" (Optional Buy Fee: £{option_to_buy:,})" if option_to_buy > 0 else ""
    db.add_inbox(
        msg_date=cur_date,
        sender="Director of Football",
        subject=f"Loan Deal Completed: {player['first_name']} {player['last_name']}",
        body=(
            f"{player['first_name']} {player['last_name']} ({player['primary_position']}, Age {player['age']}) has joined {borrower['name']} "
            f"on loan from {player['club_name']} until {loan_expiry}.\n"
            f"Loan Fee: £{loan_fee:,} | Wage Coverage: {wage_pct}%{opt_txt}."
        ),
        category="transfer",
        related_id=player_id,
        commit=False,
    )
    db.conn.commit()
    return {
        "accepted": True,
        "loan_expiry": loan_expiry,
        "reason": f"Loan agreed! {player['first_name']} {player['last_name']} joins on loan until {loan_expiry}.",
    }


def offer_player_for_loan(
    db: Database,
    user_club_id: int,
    player_id: int,
    loan_fee: int = 0,
    wage_pct: int = 80,
    option_to_buy: int = 0,
) -> dict[str, Any]:
    """Offer one of your players for loan — returns real interested AI clubs to choose from!"""
    player = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ?", (player_id, user_club_id))
    if not player:
        raise ValueError("Player not found in your club.")
    if player.get("parent_club_id"):
        raise ValueError("Cannot loan out a player who is already on loan at your club.")

    db.execute("UPDATE players SET loan_listed = 1 WHERE id = ?", (player_id,))
    loan_fee = max(0, int(loan_fee))
    wage_pct = max(20, min(100, int(wage_pct)))
    option_to_buy = max(0, int(option_to_buy))

    # Find suitable AI clubs where the player's CA fits well (Tier 2 or mid-table Tier 1 clubs love loaning youth!)
    target_rep = max(125, min(175, player["ca"] + 15))
    clubs = db.query_all(
        """
        SELECT c.id, c.name, c.short_name, c.reputation, c.transfer_budget, comp.name AS league_name
        FROM clubs c JOIN competitions comp ON c.league_id = comp.id
        WHERE c.id != ? AND c.transfer_budget >= ?
        ORDER BY ABS(c.reputation - ?) ASC
        LIMIT 10
        """,
        (user_club_id, loan_fee, target_rep),
    )
    rng = random.Random(player_id * 73 + loan_fee + wage_pct)
    rng.shuffle(clubs)

    offers = []
    max_fee_ok = int(player["market_value"] * 0.22) + 50_000
    for c in clubs[:4]:
        if loan_fee > max_fee_ok:
            continue
        offered_wage_pct = min(100, max(30, wage_pct - rng.choice([0, 0, 10, 20])))
        offered_fee = min(loan_fee, c["transfer_budget"])
        offers.append({
            "club_id": c["id"],
            "club_name": c["name"],
            "league_name": c["league_name"],
            "reputation": c["reputation"],
            "loan_fee": offered_fee,
            "wage_pct": offered_wage_pct,
            "option_to_buy": option_to_buy,
        })

    return {
        "ok": True,
        "player_id": player_id,
        "offers": offers,
        "message": (
            f"{len(offers)} club(s) are eager to take {player['first_name']} {player['last_name']} on loan!"
            if offers
            else "No clubs matched those loan terms — try reducing the loan fee or wage %."
        ),
    }


def accept_loan_out(
    db: Database,
    user_club_id: int,
    player_id: int,
    borrowing_club_id: int,
    loan_fee: int = 0,
    wage_pct: int = 80,
    option_to_buy: int = 0,
) -> dict[str, Any]:
    """Approve an AI club's loan offer and send your player out on loan."""
    player = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ?", (player_id, user_club_id))
    borrower = db.query_one("SELECT * FROM clubs WHERE id = ?", (borrowing_club_id,))
    if not player or not borrower:
        raise ValueError("Player or borrowing club not found.")

    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    season_year = int(db.get_meta("season_year", "1908") or "1908")
    loan_expiry = f"{season_year + 1}-06-30"
    loan_fee = max(0, int(loan_fee))

    db.execute(
        """
        UPDATE players
        SET club_id = ?, parent_club_id = ?, squad_status = 'senior',
            loan_expiry = ?, loan_fee = ?, loan_wage_pct = ?, loan_option_to_buy = ?, loan_listed = 0
        WHERE id = ?
        """,
        (borrowing_club_id, user_club_id, loan_expiry, loan_fee, int(wage_pct), int(option_to_buy), player_id),
        commit=False,
    )
    if loan_fee > 0:
        db.execute("UPDATE clubs SET balance = balance + ?, transfer_budget = transfer_budget + ? WHERE id = ?", (loan_fee, loan_fee, user_club_id), commit=False)
        db.execute("UPDATE clubs SET balance = balance - ?, transfer_budget = MAX(0, transfer_budget - ?) WHERE id = ?", (loan_fee, loan_fee, borrowing_club_id), commit=False)

    db.add_inbox(
        msg_date=cur_date,
        sender="Loan Manager",
        subject=f"Player Loaned Out: {player['first_name']} {player['last_name']} → {borrower['name']}",
        body=(
            f"{player['first_name']} {player['last_name']} has joined {borrower['name']} on loan until {loan_expiry} "
            f"(Loan fee: £{loan_fee:,}, Wage covered: {wage_pct}%).\n"
            f"Track his progress or recall him anytime from the 'Out on Loan' tab in your Squad."
        ),
        category="transfer",
        related_id=player_id,
        commit=False,
    )
    db.conn.commit()
    return {"ok": True, "message": f"{player['first_name']} {player['last_name']} loaned to {borrower['name']} until {loan_expiry}!"}


def recall_loaned_player(db: Database, user_club_id: int, player_id: int) -> dict[str, Any]:
    """Recall one of your players currently out on loan."""
    p = db.query_one("SELECT * FROM players WHERE id = ? AND parent_club_id = ?", (player_id, user_club_id))
    if not p:
        raise ValueError("Player is not currently loaned out from your club.")
    back_status = "u15" if p["age"] <= 15 else ("u18" if p["age"] <= 18 and p["ca"] < 120 else "senior")
    db.execute(
        """
        UPDATE players
        SET club_id = ?, parent_club_id = NULL, squad_status = ?,
            loan_expiry = '', loan_fee = 0, loan_wage_pct = 100, loan_option_to_buy = 0
        WHERE id = ?
        """,
        (user_club_id, back_status, player_id),
    )
    return {"ok": True, "message": f"Recalled {p['first_name']} {p['last_name']} back to your {back_status.upper()} squad!"}


def exercise_loan_buy_option(db: Database, user_club_id: int, player_id: int) -> dict[str, Any]:
    """Trigger the optional buy-out clause on a player currently on loan at your club."""
    p = db.query_one("SELECT * FROM players WHERE id = ? AND club_id = ? AND parent_club_id IS NOT NULL", (player_id, user_club_id))
    if not p:
        raise ValueError("Loaned-in player not found.")
    fee = int(p.get("loan_option_to_buy") or 0)
    if fee <= 0:
        raise ValueError("This loan has no optional future buy fee.")
    club = db.query_one("SELECT * FROM clubs WHERE id = ?", (user_club_id,))
    if not club or fee > club["transfer_budget"]:
        raise ValueError(f"Insufficient transfer budget (need £{fee:,}).")

    parent_id = p["parent_club_id"]
    cur_date = db.get_meta("current_date", "1908-07-15") or "1908-07-15"
    db.execute(
        """
        UPDATE players
        SET parent_club_id = NULL, loan_expiry = '', loan_fee = 0, loan_wage_pct = 100,
            loan_option_to_buy = 0, contract_expiry = ?, retained_status = 'contracted', morale = MIN(100, morale + 8)
        WHERE id = ?
        """,
        (f"{int(cur_date[:4]) + 4}-06-30", player_id),
        commit=False,
    )
    db.execute("UPDATE clubs SET balance = balance - ?, transfer_budget = transfer_budget - ? WHERE id = ?", (fee, fee, user_club_id), commit=False)
    db.execute("UPDATE clubs SET balance = balance + ?, transfer_budget = transfer_budget + ? WHERE id = ?", (fee, int(fee * 0.8), parent_id), commit=False)
    db.add_inbox(
        msg_date=cur_date,
        sender="Director of Football",
        subject=f"Loan Made Permanent: {p['first_name']} {p['last_name']}",
        body=f"You triggered the £{fee:,} option-to-buy clause! {p['first_name']} {p['last_name']} is now permanently registered at {club['name']}.",
        category="transfer",
        related_id=player_id,
        commit=False,
    )
    db.conn.commit()
    return {"ok": True, "message": f"Option-to-Buy triggered (£{fee:,})! {p['first_name']} {p['last_name']} signed permanently!"}


def process_expired_loans(db: Database, user_club_id: int | None, cur_date_str: str) -> int:
    """Automatically return all expired loans to their parent_club_id at end of loan term."""
    due = db.query_all(
        """
        SELECT p.*, bc.name AS borrower_name, pc.name AS parent_name
        FROM players p
        LEFT JOIN clubs bc ON p.club_id = bc.id
        LEFT JOIN clubs pc ON p.parent_club_id = pc.id
        WHERE p.parent_club_id IS NOT NULL AND p.loan_expiry != '' AND p.loan_expiry <= ?
        """,
        (cur_date_str,),
    )
    for p in due:
        back_status = "u15" if p["age"] <= 15 else ("u18" if p["age"] <= 18 and p["ca"] < 120 else "senior")
        db.execute(
            """
            UPDATE players
            SET club_id = ?, parent_club_id = NULL, squad_status = ?,
                loan_expiry = '', loan_fee = 0, loan_wage_pct = 100, loan_option_to_buy = 0
            WHERE id = ?
            """,
            (p["parent_club_id"], back_status, p["id"]),
            commit=False,
        )
        if user_club_id and p["parent_club_id"] == user_club_id:
            avg_r = round(p["rating_sum"] / p["apps"], 2) if p["apps"] > 0 else 0.0
            db.add_inbox(
                msg_date=cur_date_str,
                sender="Loan Manager",
                subject=f"Loan Return: {p['first_name']} {p['last_name']} Returns from {p['borrower_name']}",
                body=(
                    f"{p['first_name']} {p['last_name']} has completed his loan spell at {p['borrower_name']}.\n"
                    f"Loan Stats: {p['apps']} apps, {p['goals']} goals, {p['assists']} assists, Avg Rating {avg_r:.2f}.\n"
                    f"Current Ability: CA {p['ca']} / PA {p['pa']}."
                ),
                category="transfer",
                related_id=p["id"],
                commit=False,
            )
    return len(due)
