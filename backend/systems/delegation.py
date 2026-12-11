"""Flexible Staff Delegation Engine (Full Control / Pure Tactical Coach / Director of Football)."""
from __future__ import annotations

import json
from typing import Any

from backend.constants import DEFAULT_DELEGATION, DELEGATION_PRESETS
from backend.db.database import Database
from backend.systems.interviews import answer_interview
from backend.systems.management import dispatch_scout_mission


def get_delegation(db: Database) -> dict[str, str]:
    raw = db.get_meta("delegation_json")
    if not raw:
        return dict(DEFAULT_DELEGATION)
    try:
        data = json.loads(raw)
        return {**DEFAULT_DELEGATION, **data}
    except Exception:
        return dict(DEFAULT_DELEGATION)


def update_delegation(db: Database, updates: dict[str, Any]) -> dict[str, str]:
    cur = get_delegation(db)
    preset = updates.get("preset")
    if preset in DELEGATION_PRESETS:
        cur["preset"] = preset
        cur.update(DELEGATION_PRESETS[preset])
    else:
        for k in ("training", "youth_contracts", "press_conferences", "scouting", "matchday_tactics"):
            if updates.get(k) in ("user", "assistant"):
                cur[k] = updates[k]
        cur["preset"] = "Custom"
    db.set_meta("delegation_json", json.dumps(cur))
    return cur


def run_delegated_staff_tasks(db: Database, user_club_id: int, cur_date: str) -> dict[str, int]:
    """Execute any micro-tasks delegated to AI Staff (runs weekly on Mondays)."""
    deleg = get_delegation(db)
    actions = {"training_tuned": 0, "youth_renewed": 0, "press_handled": 0, "scouts_sent": 0}

    # 1. Delegated Training Optimization
    if deleg.get("training") == "assistant":
        pos_focus = {
            "GK": "Goalkeeping", "DC": "Defending", "DL": "Defending", "DR": "Defending",
            "WBL": "Wing Play", "WBR": "Wing Play", "DM": "Defending",
            "MC": "Playmaking", "AMC": "Playmaking", "ML": "Wing Play", "MR": "Wing Play",
            "AML": "Wing Play", "AMR": "Wing Play", "ST": "Finishing",
        }
        players = db.query_all(
            "SELECT id, primary_position, training_focus FROM players WHERE club_id = ? AND age <= 24",
            (user_club_id,),
        )
        for p in players:
            ideal = pos_focus.get(p["primary_position"], "Balanced")
            if p["training_focus"] == "Balanced" and ideal != "Balanced":
                db.execute("UPDATE players SET training_focus = ? WHERE id = ?", (ideal, p["id"]), commit=False)
                actions["training_tuned"] += 1

    # 2. Delegated Youth Contracts & Promotions
    if deleg.get("youth_contracts") == "assistant":
        cur_year = int(cur_date[:4])
        expiring_youth = db.query_all(
            """
            SELECT id, first_name, last_name, pa FROM players
            WHERE club_id = ? AND squad_status IN ('u15', 'u18')
              AND pa >= 135 AND CAST(SUBSTR(contract_expiry, 1, 4) AS INTEGER) <= ?
            """,
            (user_club_id, cur_year + 1),
        )
        for yp in expiring_youth:
            db.execute(
                "UPDATE players SET contract_expiry = ?, retained_status = 'contracted' WHERE id = ?",
                (f"{cur_year + 4}-06-30", yp["id"]),
                commit=False,
            )
            actions["youth_renewed"] += 1

    # 3. Delegated Press Conferences
    if deleg.get("press_conferences") == "assistant":
        open_ivs = db.query_all("SELECT id, options_json FROM interviews WHERE answered = 0")
        for iv in open_ivs:
            opts = json.loads(iv["options_json"] or "[]")
            # Assistant picks diplomatic/calm safe option
            chosen = next((o["id"] for o in opts if o.get("tone") in ("Calm", "Diplomatic", "Visionary")), opts[0]["id"] if opts else None)
            if chosen:
                answer_interview(db, user_club_id, iv["id"], option_id=chosen)
                actions["press_handled"] += 1

    # 4. Delegated Scouting Dispatch (sends max 1 rail scout if none currently travelling)
    if deleg.get("scouting") == "assistant":
        active = db.query_one("SELECT COUNT(*) AS c FROM scout_assignments WHERE status = 'in_transit'")["c"]
        if active == 0:
            prospect = db.query_one(
                """
                SELECT id FROM players
                WHERE club_id != ? AND age BETWEEN 15 AND 22
                  AND id NOT IN (SELECT player_id FROM scouted_players)
                  AND id NOT IN (SELECT player_id FROM scout_assignments)
                ORDER BY pa DESC LIMIT 1
                """,
                (user_club_id,),
            )
            if prospect:
                try:
                    dispatch_scout_mission(db, user_club_id, prospect["id"])
                    actions["scouts_sent"] += 1
                except Exception:
                    pass

    return actions
