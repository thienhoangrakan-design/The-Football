"""Press Conference & Special Event Interview Engine (Preset Options + Free-Text AI Evaluator)."""
from __future__ import annotations

import json
import re
from typing import Any

from backend.db.database import Database


def create_interview(
    db: Database,
    event_date: str,
    event_type: str,
    title: str,
    journalist: str,
    question: str,
    options: list[dict[str, Any]],
    related_player_id: int | None = None,
    commit: bool = True,
) -> int:
    return db.execute(
        """
        INSERT INTO interviews (event_date, event_type, title, journalist, question, options_json, related_player_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (event_date, event_type, title, journalist, question, json.dumps(options), related_player_id),
        commit=commit,
    )


def create_signing_unveiling_interview(
    db: Database, event_date: str, club_name: str, player: dict[str, Any], fee: int, commit: bool = True
) -> int:
    pname = f"{player['first_name']} {player['last_name']}"
    options = [
        {
            "id": "praise_star",
            "tone": "Passionate",
            "text": f"{pname} is a tremendous signing for {club_name} — the supporters are going to love watching him.",
            "effects": {"player_morale": 10, "squad_morale": 4, "board": 3, "union": 0},
        },
        {
            "id": "tactical_fit",
            "tone": "Calm",
            "text": f"We scouted {pname} extensively. He fits our tactical system and will earn his place through hard work.",
            "effects": {"player_morale": 6, "squad_morale": 3, "board": 4, "union": 0},
        },
        {
            "id": "ambitious",
            "tone": "Assertive",
            "text": f"Signing {pname} proves {club_name} are here to win trophies — our rivals should take notice.",
            "effects": {"player_morale": 7, "squad_morale": 5, "board": 2, "union": 0},
        },
        {
            "id": "deflect",
            "tone": "Cautious",
            "text": "Let's not put too much pressure on him immediately; give him time to settle into the dressing room.",
            "effects": {"player_morale": 4, "squad_morale": 1, "board": 0, "union": 0},
        },
    ]
    return create_interview(
        db=db,
        event_date=event_date,
        event_type="signing",
        title=f"Press Unveiling: {pname} Joins {club_name}",
        journalist="Arthur Pendelton — The Athletic News",
        question=(
            f"Manager, {club_name} have just completed the £{fee:,} signing of {pname} ({player['primary_position']}, Age {player['age']}). "
            f"What convinced you to bring him here, and what can fans expect this season?"
        ),
        options=options,
        related_player_id=player["id"],
        commit=commit,
    )


def create_union_strike_interview(
    db: Database, event_date: str, club_name: str, strike_count: int, commit: bool = True
) -> int:
    options = [
        {
            "id": "back_players",
            "tone": "Sympathetic",
            "text": "The players deserve fair wages for risking life and limb in rain and mud. I support dialogue with Charlie Roberts and the Union.",
            "effects": {"player_morale": 8, "squad_morale": 8, "board": -4, "union": -18, "end_strike": True},
        },
        {
            "id": "balanced_talks",
            "tone": "Diplomatic",
            "text": "Both the Board and the Players' Union care about football. We will sit down calmly and resolve this before matchday.",
            "effects": {"player_morale": 4, "squad_morale": 4, "board": 2, "union": -10, "end_strike": True},
        },
        {
            "id": "back_board",
            "tone": "Firm",
            "text": "No player is bigger than the club. Contracts and League rules must be respected — anyone refusing to play will be fined.",
            "effects": {"player_morale": -6, "squad_morale": -5, "board": 8, "union": 10, "end_strike": False},
        },
        {
            "id": "no_comment",
            "tone": "Cautious",
            "text": "That is an internal matter between the club directors and the dressing room. Next question.",
            "effects": {"player_morale": -1, "squad_morale": -1, "board": 1, "union": 2, "end_strike": False},
        },
    ]
    return create_interview(
        db=db,
        event_date=event_date,
        event_type="union_strike",
        title="1908 Players' Union Crisis — Strike Threat!",
        journalist="Edward Vance — Sporting Chronicle",
        question=(
            f"Charlie Roberts and the newly formed Players' Union are protesting the wage ceiling, and {strike_count} player(s) "
            f"at {club_name} have threatened to strike! Do you side with your players or with the League directors?"
        ),
        options=options,
        commit=commit,
    )


def evaluate_free_text_answer(event_type: str, text: str) -> dict[str, Any]:
    """Multilingual (EN/VI/FR) semantic evaluator for custom free-text manager press answers."""
    low = text.lower().strip()
    words = set(re.findall(r"[a-zA-ZÀ-ỹ0-9']+", low))

    pos_kw = {
        "great", "talent", "love", "proud", "happy", "win", "title", "champion", "trophy", "believe", "trust",
        "team", "fans", "supporters", "hard", "work", "future", "wonderkid", "star", "quality", "brilliant",
        "tuyệt", "tin", "tưởng", "vô", "địch", "hạnh", "phúc", "cống", "hiến", "tài", "năng", "cổ", "động", "viên",
        "fier", "gagner", "titre", "talent", "confiance", "équipe", "supporters", "superbe",
    }
    aggressive_kw = {
        "crush", "destroy", "weak", "rubbish", "useless", "pathetic", "stupid", "sack", "fine", "punish", "shut",
        "ngu", "kém", "phạt", "đuổi", "đập", "nghiền", "nát", "vớ", "vẩn", "không", "xứng",
        "nul", "punir", "amende", "écraser", "ridicule",
    }
    union_pro_kw = {
        "union", "fair", "wage", "salary", "pay", "roberts", "rights", "support", "dialogue", "negotiate",
        "công", "đoàn", "lương", "công", "bằng", "ủng", "hộ", "đối", "thoại", "quyền", "lợi",
        "syndicat", "salaire", "juste", "droits", "dialogue",
    }
    humble_kw = {
        "patience", "time", "calm", "step", "humble", "respect", "tactical", "system", "learn", "develop",
        "kiên", "nhẫn", "thời", "gian", "khiêm", "tốn", "tôn", "trọng", "chiến", "thuật", "phát", "triển",
        "patience", "humble", "respect", "tactique", "calme",
    }

    pos_hits = len(words & pos_kw)
    agg_hits = len(words & aggressive_kw)
    union_hits = len(words & union_pro_kw)
    humble_hits = len(words & humble_kw)

    effects = {"player_morale": 3, "squad_morale": 2, "board": 2, "union": 0, "end_strike": False}

    if len(low) < 6:
        reaction = "Journalists murmur at your terse reply — 'Short on words today, boss?' runs the evening headline."
        effects = {"player_morale": 0, "squad_morale": 0, "board": -1, "union": 0, "end_strike": False}
    elif event_type == "union_strike" and union_hits >= 1 and agg_hits == 0:
        reaction = (
            "Your constructive stance toward the Players' Union makes front-page news! "
            "Charlie Roberts's representatives welcome your willingness to talk, cooling strike tensions immediately."
        )
        effects = {"player_morale": 7, "squad_morale": 7, "board": -2, "union": -16, "end_strike": True}
    elif agg_hits >= 1:
        reaction = (
            "Gasps echo across the press room as reporters scribble frantically! "
            "Your fiery, uncompromising remarks dominate tomorrow's back pages — firing up some competitors while ruffling feathers."
        )
        effects = {"player_morale": -3, "squad_morale": -2, "board": 3 if event_type == "union_strike" else -3, "union": 8 if event_type == "union_strike" else 0, "end_strike": False}
    elif pos_hits >= 2:
        reaction = (
            "The press room applauds your passionate vision! Supporters flood the streets with excitement, "
            "and your dressing room responds with a surge in belief."
        )
        effects = {"player_morale": 9, "squad_morale": 6, "board": 4, "union": -4, "end_strike": event_type == "union_strike"}
    elif humble_hits >= 1:
        reaction = (
            "Experienced correspondents praise your measured, thoughtful tone. "
            "The Board appreciates your professionalism and calm stewardship."
        )
        effects = {"player_morale": 5, "squad_morale": 3, "board": 5, "union": -6, "end_strike": event_type == "union_strike"}
    else:
        reaction = (
            "Reporters note your candid personal comments in tomorrow's sporting papers, "
            "drawing respectful nods from both the supporters and the dressing room."
        )
        effects = {"player_morale": 4, "squad_morale": 3, "board": 2, "union": -3, "end_strike": False}

    return {"reaction": reaction, "effects": effects}


def answer_interview(
    db: Database, user_club_id: int, interview_id: int, option_id: str | None = None, custom_text: str | None = None
) -> dict[str, Any]:
    iv = db.query_one("SELECT * FROM interviews WHERE id = ?", (interview_id,))
    if not iv:
        raise ValueError("Interview not found.")
    if iv["answered"]:
        return {"already_answered": True, "interview": iv}

    options = json.loads(iv["options_json"] or "[]")
    if custom_text and custom_text.strip():
        user_answer = custom_text.strip()
        ev = evaluate_free_text_answer(iv["event_type"], user_answer)
        ai_reaction = ev["reaction"]
        effects = ev["effects"]
    else:
        opt = next((o for o in options if o["id"] == option_id), options[0] if options else None)
        if not opt:
            raise ValueError("No valid response option.")
        user_answer = opt["text"]
        effects = opt.get("effects", {})
        ai_reaction = f"The press room reacts to your {opt.get('tone', 'measured')} statement, printing it prominently in tomorrow's morning edition."

    # Apply real gameplay impacts
    p_mor = int(effects.get("player_morale", 0))
    sq_mor = int(effects.get("squad_morale", 0))
    brd = int(effects.get("board", 0))
    un_delta = int(effects.get("union", 0))
    end_strike = bool(effects.get("end_strike", False))

    if iv["related_player_id"] and p_mor:
        db.execute(
            "UPDATE players SET morale = MAX(20, MIN(100, morale + ?)) WHERE id = ?",
            (p_mor, iv["related_player_id"]),
            commit=False,
        )
    if sq_mor:
        db.execute(
            "UPDATE players SET morale = MAX(20, MIN(100, morale + ?)) WHERE club_id = ? AND squad_status = 'senior'",
            (sq_mor, user_club_id),
            commit=False,
        )
    if brd:
        db.execute(
            "UPDATE clubs SET board_confidence = MAX(10, MIN(100, board_confidence + ?)) WHERE id = ?",
            (brd, user_club_id),
            commit=False,
        )
    if un_delta:
        cur_u = int(db.get_meta("union_tension", "48") or "48")
        db.set_meta("union_tension", max(0, min(100, cur_u + un_delta)), commit=False)
    if end_strike:
        db.execute("UPDATE players SET on_strike = 0 WHERE club_id = ?", (user_club_id,), commit=False)

    parts = []
    if sq_mor:
        parts.append(f"Squad Morale {sq_mor:+d}")
    if brd:
        parts.append(f"Board Confidence {brd:+d}")
    if un_delta:
        parts.append(f"Union Tension {un_delta:+d}")
    if end_strike:
        parts.append("Strike Resolved!")
    impact_summary = " • ".join(parts) if parts else "Measured Press Reception"

    db.execute(
        """
        UPDATE interviews
        SET answered = 1, user_answer = ?, ai_reaction = ?, impact_summary = ?
        WHERE id = ?
        """,
        (user_answer, ai_reaction, impact_summary, interview_id),
        commit=False,
    )
    cur_date = db.get_meta("current_date", iv["event_date"]) or iv["event_date"]
    db.add_inbox(
        msg_date=cur_date,
        sender=iv["journalist"],
        subject=f"Press Coverage: {iv['title']}",
        body=f"Your Quote:\n\"{user_answer}\"\n\nPress Reaction:\n{ai_reaction}\n\nImpact: {impact_summary}",
        category="news",
        commit=False,
    )
    db.conn.commit()
    return {
        "ok": True,
        "user_answer": user_answer,
        "ai_reaction": ai_reaction,
        "impact_summary": impact_summary,
    }
