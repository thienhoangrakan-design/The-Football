"""Role & Position Suitability Calculator, Form & Team Chemistry Engine."""
from __future__ import annotations

import json
from typing import Any

# Key attributes weighted for every FM Role (on 1-100 scale)
ROLE_KEY_ATTRS: dict[str, list[str]] = {
    "Goalkeeper": ["gk_reflexes", "gk_handling", "gk_one_on_ones", "gk_aerial_reach", "positioning", "concentration"],
    "Sweeper Keeper": ["gk_reflexes", "gk_one_on_ones", "gk_handling", "anticipation", "decisions", "passing", "agility"],
    "Central Defender": ["marking", "tackling", "heading", "positioning", "jumping_reach", "strength", "concentration"],
    "Ball-Playing Defender": ["marking", "tackling", "positioning", "passing", "composure", "decisions", "first_touch"],
    "No-Nonsense Centre-Back": ["marking", "tackling", "heading", "strength", "bravery", "aggression", "positioning"],
    "Libero": ["passing", "vision", "decisions", "composure", "tackling", "positioning", "dribbling"],
    "Full-Back": ["tackling", "marking", "positioning", "stamina", "pace", "crossing", "work_rate"],
    "Wing-Back": ["crossing", "pace", "acceleration", "stamina", "work_rate", "dribbling", "tackling"],
    "Complete Wing-Back": ["crossing", "dribbling", "pace", "stamina", "off_the_ball", "technique", "tackling"],
    "Inverted Wing-Back": ["passing", "vision", "decisions", "positioning", "tackling", "stamina", "work_rate"],
    "Defensive Midfielder": ["tackling", "positioning", "marking", "work_rate", "stamina", "decisions", "passing"],
    "Deep-Lying Playmaker": ["passing", "vision", "first_touch", "composure", "decisions", "technique", "positioning"],
    "Anchor Man": ["tackling", "marking", "positioning", "concentration", "strength", "decisions", "anticipation"],
    "Half-Back": ["positioning", "tackling", "marking", "heading", "passing", "stamina", "leadership"],
    "Ball-Winning Midfielder": ["tackling", "aggression", "work_rate", "stamina", "bravery", "marking", "strength"],
    "Regista": ["passing", "vision", "technique", "flair", "composure", "first_touch", "decisions"],
    "Central Midfielder": ["passing", "first_touch", "decisions", "teamwork", "work_rate", "stamina", "technique"],
    "Box-to-Box Midfielder": ["stamina", "work_rate", "passing", "tackling", "off_the_ball", "decisions", "finishing"],
    "Advanced Playmaker": ["passing", "vision", "first_touch", "technique", "decisions", "flair", "composure"],
    "Mezzala": ["dribbling", "passing", "vision", "off_the_ball", "acceleration", "stamina", "technique"],
    "Carrilero": ["teamwork", "work_rate", "stamina", "passing", "positioning", "decisions", "tackling"],
    "Winger": ["crossing", "dribbling", "pace", "acceleration", "agility", "technique", "off_the_ball"],
    "Wide Midfielder": ["crossing", "passing", "work_rate", "stamina", "teamwork", "decisions", "tackling"],
    "Inverted Winger": ["dribbling", "passing", "crossing", "acceleration", "agility", "technique", "finishing"],
    "Inside Forward": ["dribbling", "finishing", "acceleration", "pace", "off_the_ball", "technique", "composure"],
    "Raumdeuter": ["off_the_ball", "anticipation", "decisions", "composure", "finishing", "concentration", "balance"],
    "Attacking Midfielder": ["passing", "first_touch", "technique", "decisions", "off_the_ball", "finishing", "vision"],
    "Shadow Striker": ["finishing", "off_the_ball", "anticipation", "acceleration", "composure", "dribbling", "first_touch"],
    "Trequartista": ["flair", "vision", "passing", "dribbling", "technique", "first_touch", "off_the_ball"],
    "Enganche": ["passing", "vision", "technique", "first_touch", "composure", "decisions", "flair"],
    "Advanced Forward": ["finishing", "pace", "acceleration", "off_the_ball", "dribbling", "composure", "first_touch"],
    "Poacher": ["finishing", "off_the_ball", "anticipation", "composure", "first_touch", "acceleration"],
    "Pressing Forward": ["work_rate", "stamina", "aggression", "bravery", "anticipation", "pace", "finishing"],
    "Complete Forward": ["finishing", "heading", "dribbling", "first_touch", "strength", "off_the_ball", "passing"],
    "Deep-Lying Forward": ["passing", "first_touch", "decisions", "strength", "finishing", "teamwork", "vision"],
    "Target Forward": ["heading", "jumping_reach", "strength", "bravery", "balance", "finishing", "first_touch"],
    "False Nine": ["passing", "vision", "dribbling", "first_touch", "decisions", "technique", "off_the_ball"],
}

# Related positions that get partial familiarity even if not listed as secondary
ADJACENT_POS = {
    "DL": {"WBL", "ML", "DC"}, "DR": {"WBR", "MR", "DC"},
    "WBL": {"DL", "ML", "AML"}, "WBR": {"DR", "MR", "AMR"},
    "DC": {"DM", "DL", "DR"},
    "DM": {"MC", "DC"}, "MC": {"DM", "AMC", "ML", "MR"},
    "ML": {"AML", "DL", "WBL", "MC"}, "MR": {"AMR", "DR", "WBR", "MC"},
    "AML": {"ML", "AMC", "ST", "AMR"}, "AMR": {"MR", "AMC", "ST", "AML"},
    "AMC": {"MC", "ST", "AML", "AMR"}, "ST": {"AMC", "AML", "AMR"},
}


def positional_familiarity(player: dict[str, Any], target_pos: str) -> tuple[float, str]:
    """Return (multiplier 0..1, label) for how naturally a player plays target_pos."""
    prim = player.get("primary_position", "")
    secs = {s.strip() for s in (player.get("secondary_positions") or "").split(",") if s.strip()}
    if prim == target_pos:
        return 1.00, "Natural"
    if target_pos == "GK" or prim == "GK":
        return 0.15, "Unnatural (GK)"
    if target_pos in secs:
        return 0.90, "Accomplished"
    if target_pos in ADJACENT_POS.get(prim, set()):
        return 0.76, "Competent"
    return 0.52, "Out of Position"


def calculate_role_suitability(
    player: dict[str, Any], target_pos: str, role: str, duty: str = "Support"
) -> dict[str, Any]:
    """Compute 0-100 Role & Position Fit Score (incorporating Role Key Attrs, Position, Form & Chemistry)."""
    pos_mult, pos_label = positional_familiarity(player, target_pos)
    key_attrs = ROLE_KEY_ATTRS.get(role, ["passing", "decisions", "first_touch", "stamina"])
    attr_vals = [float(player.get(a, 50)) for a in key_attrs]
    role_attr_avg = sum(attr_vals) / max(1, len(attr_vals))

    # Duty nudges: Attack rewards off_the_ball/finishing/pace; Defend rewards positioning/tackling/concentration
    duty_bonus = 0.0
    if duty == "Attack":
        duty_bonus = ((player.get("off_the_ball", 50) + player.get("pace", 50)) / 2.0 - 50.0) * 0.12
    elif duty in ("Defend", "Cover"):
        duty_bonus = ((player.get("positioning", 50) + player.get("concentration", 50)) / 2.0 - 50.0) * 0.12

    raw_fit = (role_attr_avg + duty_bonus) * pos_mult

    # Factor in current form & chemistry slightly for recommendation ranking
    form = float(player.get("form_score", 68))
    chem = float(player.get("team_chemistry", 76))
    fit_score = max(1, min(100, int(round(raw_fit * 0.86 + form * 0.08 + chem * 0.06))))

    # Effective match multiplier (0.72..1.14) — explains why an out-of-form / poor-fit star can underperform!
    form_mod = (form - 65.0) / 160.0       # ~ -0.15 to +0.20
    chem_mod = (chem - 70.0) / 220.0       # ~ -0.15 to +0.13
    tactic_mod = (pos_mult - 0.88) * 0.45  # penalty if playing out of position
    match_mult = max(0.70, min(1.16, 1.0 + form_mod + chem_mod + tactic_mod))

    return {
        "fit_score": fit_score,
        "pos_familiarity": round(pos_mult * 100),
        "pos_label": pos_label,
        "role_attr_avg": round(role_attr_avg, 1),
        "match_mult": round(match_mult, 3),
    }


def form_label(form_score: int, recent_ratings: list[float]) -> tuple[str, str]:
    avg_r = round(sum(recent_ratings) / len(recent_ratings), 2) if recent_ratings else 0.0
    suffix = f" ({avg_r:.1f})" if avg_r > 0 else ""
    if form_score >= 82:
        return f"🔥 Superb{suffix}", "green"
    if form_score >= 72:
        return f"↑ Good{suffix}", "cyan"
    if form_score >= 60:
        return f"→ Steady{suffix}", ""
    if form_score >= 48:
        return f"↓ Poor{suffix}", "amber"
    return f"❄ Slump{suffix}", "red"


def update_player_form_after_match(
    existing_ratings_json: str, new_rating: float, current_form: int
) -> tuple[str, int]:
    ratings = json.loads(existing_ratings_json or "[]")
    ratings.append(round(float(new_rating), 2))
    ratings = ratings[-5:]
    avg_r = sum(ratings) / len(ratings)
    # Map 5.5..8.5 rating band onto 35..96 form score, blended smoothly with previous form
    target_form = max(25, min(98, int(round(65 + (avg_r - 6.7) * 18.0))))
    new_form = max(20, min(99, int(round(current_form * 0.35 + target_form * 0.65))))
    return json.dumps(ratings), new_form
