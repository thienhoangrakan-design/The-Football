"""Shared constants for The Football (1908 Era + Modern Systems, 1-100 Attribute Scale)."""

POSITIONS = [
    "GK", "DL", "DC", "DR", "WBL", "WBR", "DM",
    "ML", "MC", "MR", "AML", "AMC", "AMR", "ST"
]

POSITION_GROUPS = {
    "GK": "Goalkeeper",
    "DL": "Defender", "DC": "Defender", "DR": "Defender",
    "WBL": "Defender", "WBR": "Defender",
    "DM": "Midfielder", "ML": "Midfielder", "MC": "Midfielder", "MR": "Midfielder",
    "AML": "Midfielder", "AMC": "Midfielder", "AMR": "Midfielder",
    "ST": "Forward",
}

TECHNICAL_ATTRS = [
    "corners", "crossing", "dribbling", "finishing", "first_touch",
    "free_kick", "heading", "long_shots", "long_throws", "marking",
    "passing", "penalty_taking", "tackling", "technique"
]

MENTAL_ATTRS = [
    "aggression", "anticipation", "bravery", "composure", "concentration",
    "decisions", "determination", "flair", "leadership", "off_the_ball",
    "positioning", "teamwork", "vision", "work_rate"
]

PHYSICAL_ATTRS = [
    "acceleration", "agility", "balance", "jumping_reach",
    "natural_fitness", "pace", "stamina", "strength"
]

GK_ATTRS = [
    "gk_reflexes", "gk_handling", "gk_one_on_ones", "gk_aerial_reach"
]

ALL_ATTRS = TECHNICAL_ATTRS + MENTAL_ATTRS + PHYSICAL_ATTRS + GK_ATTRS

ROLES_BY_POSITION = {
    "GK": [
        {"role": "Goalkeeper", "duties": ["Defend"]},
        {"role": "Sweeper Keeper", "duties": ["Defend", "Support", "Attack"]},
    ],
    "DC": [
        {"role": "Central Defender", "duties": ["Defend", "Stopper", "Cover"]},
        {"role": "Ball-Playing Defender", "duties": ["Defend", "Stopper", "Cover"]},
        {"role": "No-Nonsense Centre-Back", "duties": ["Defend", "Stopper", "Cover"]},
        {"role": "Libero", "duties": ["Support", "Attack"]},
    ],
    "DL": [
        {"role": "Full-Back", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Wing-Back", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Inverted Wing-Back", "duties": ["Defend", "Support", "Attack"]},
    ],
    "DR": [
        {"role": "Full-Back", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Wing-Back", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Inverted Wing-Back", "duties": ["Defend", "Support", "Attack"]},
    ],
    "WBL": [
        {"role": "Wing-Back", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Complete Wing-Back", "duties": ["Support", "Attack"]},
    ],
    "WBR": [
        {"role": "Wing-Back", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Complete Wing-Back", "duties": ["Support", "Attack"]},
    ],
    "DM": [
        {"role": "Defensive Midfielder", "duties": ["Defend", "Support"]},
        {"role": "Deep-Lying Playmaker", "duties": ["Defend", "Support"]},
        {"role": "Anchor Man", "duties": ["Defend"]},
        {"role": "Half-Back", "duties": ["Defend"]},
        {"role": "Ball-Winning Midfielder", "duties": ["Defend", "Support"]},
        {"role": "Regista", "duties": ["Support"]},
    ],
    "MC": [
        {"role": "Central Midfielder", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Box-to-Box Midfielder", "duties": ["Support"]},
        {"role": "Deep-Lying Playmaker", "duties": ["Defend", "Support"]},
        {"role": "Advanced Playmaker", "duties": ["Support", "Attack"]},
        {"role": "Mezzala", "duties": ["Support", "Attack"]},
        {"role": "Carrilero", "duties": ["Support"]},
        {"role": "Ball-Winning Midfielder", "duties": ["Defend", "Support"]},
    ],
    "ML": [
        {"role": "Winger", "duties": ["Support", "Attack"]},
        {"role": "Wide Midfielder", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Inverted Winger", "duties": ["Support", "Attack"]},
    ],
    "MR": [
        {"role": "Winger", "duties": ["Support", "Attack"]},
        {"role": "Wide Midfielder", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Inverted Winger", "duties": ["Support", "Attack"]},
    ],
    "AML": [
        {"role": "Inside Forward", "duties": ["Support", "Attack"]},
        {"role": "Winger", "duties": ["Support", "Attack"]},
        {"role": "Inverted Winger", "duties": ["Support", "Attack"]},
        {"role": "Raumdeuter", "duties": ["Attack"]},
    ],
    "AMR": [
        {"role": "Inside Forward", "duties": ["Support", "Attack"]},
        {"role": "Winger", "duties": ["Support", "Attack"]},
        {"role": "Inverted Winger", "duties": ["Support", "Attack"]},
        {"role": "Raumdeuter", "duties": ["Attack"]},
    ],
    "AMC": [
        {"role": "Attacking Midfielder", "duties": ["Support", "Attack"]},
        {"role": "Advanced Playmaker", "duties": ["Support", "Attack"]},
        {"role": "Shadow Striker", "duties": ["Attack"]},
        {"role": "Trequartista", "duties": ["Attack"]},
        {"role": "Enganche", "duties": ["Support"]},
    ],
    "ST": [
        {"role": "Advanced Forward", "duties": ["Attack"]},
        {"role": "Poacher", "duties": ["Attack"]},
        {"role": "Pressing Forward", "duties": ["Defend", "Support", "Attack"]},
        {"role": "Complete Forward", "duties": ["Support", "Attack"]},
        {"role": "Deep-Lying Forward", "duties": ["Support", "Attack"]},
        {"role": "Target Forward", "duties": ["Support", "Attack"]},
        {"role": "False Nine", "duties": ["Support"]},
    ],
}

# Classic 1908 Pioneer Formations + Modern Tactical Formations
FORMATIONS = {
    "2-3-5 Pyramid (1908)": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Goalkeeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DC", "x": 0.20, "y": 0.34, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.66, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "MC", "x": 0.42, "y": 0.22, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 4, "pos": "DM", "x": 0.38, "y": 0.50, "default_role": "Half-Back", "default_duty": "Defend"},
        {"slot": 5, "pos": "MC", "x": 0.42, "y": 0.78, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 6, "pos": "AML", "x": 0.74, "y": 0.12, "default_role": "Winger", "default_duty": "Attack"},
        {"slot": 7, "pos": "AMC", "x": 0.68, "y": 0.32, "default_role": "Shadow Striker", "default_duty": "Attack"},
        {"slot": 8, "pos": "ST", "x": 0.82, "y": 0.50, "default_role": "Complete Forward", "default_duty": "Attack"},
        {"slot": 9, "pos": "AMC", "x": 0.68, "y": 0.68, "default_role": "Advanced Playmaker", "default_duty": "Attack"},
        {"slot": 10, "pos": "AMR", "x": 0.74, "y": 0.88, "default_role": "Winger", "default_duty": "Attack"},
    ],
    "3-2-5 WM (Classic)": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Goalkeeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DL", "x": 0.20, "y": 0.20, "default_role": "Full-Back", "default_duty": "Defend"},
        {"slot": 2, "pos": "DC", "x": 0.18, "y": 0.50, "default_role": "Central Defender", "default_duty": "Stopper"},
        {"slot": 3, "pos": "DR", "x": 0.20, "y": 0.80, "default_role": "Full-Back", "default_duty": "Defend"},
        {"slot": 4, "pos": "DM", "x": 0.38, "y": 0.35, "default_role": "Ball-Winning Midfielder", "default_duty": "Defend"},
        {"slot": 5, "pos": "DM", "x": 0.38, "y": 0.65, "default_role": "Deep-Lying Playmaker", "default_duty": "Support"},
        {"slot": 6, "pos": "AMC", "x": 0.60, "y": 0.34, "default_role": "Attacking Midfielder", "default_duty": "Support"},
        {"slot": 7, "pos": "AMC", "x": 0.60, "y": 0.66, "default_role": "Advanced Playmaker", "default_duty": "Attack"},
        {"slot": 8, "pos": "AML", "x": 0.78, "y": 0.14, "default_role": "Winger", "default_duty": "Attack"},
        {"slot": 9, "pos": "ST", "x": 0.82, "y": 0.50, "default_role": "Poacher", "default_duty": "Attack"},
        {"slot": 10, "pos": "AMR", "x": 0.78, "y": 0.86, "default_role": "Winger", "default_duty": "Attack"},
    ],
    "2-3-2-3 Metodo": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Goalkeeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DC", "x": 0.19, "y": 0.34, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 2, "pos": "DC", "x": 0.19, "y": 0.66, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "MC", "x": 0.38, "y": 0.22, "default_role": "Mezzala", "default_duty": "Support"},
        {"slot": 4, "pos": "DM", "x": 0.34, "y": 0.50, "default_role": "Regista", "default_duty": "Support"},
        {"slot": 5, "pos": "MC", "x": 0.38, "y": 0.78, "default_role": "Mezzala", "default_duty": "Support"},
        {"slot": 6, "pos": "AMC", "x": 0.58, "y": 0.34, "default_role": "Trequartista", "default_duty": "Attack"},
        {"slot": 7, "pos": "AMC", "x": 0.58, "y": 0.66, "default_role": "Attacking Midfielder", "default_duty": "Support"},
        {"slot": 8, "pos": "AML", "x": 0.78, "y": 0.18, "default_role": "Inside Forward", "default_duty": "Attack"},
        {"slot": 9, "pos": "ST", "x": 0.82, "y": 0.50, "default_role": "Deep-Lying Forward", "default_duty": "Attack"},
        {"slot": 10, "pos": "AMR", "x": 0.78, "y": 0.82, "default_role": "Inside Forward", "default_duty": "Attack"},
    ],
    "4-2-3-1": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Sweeper Keeper", "default_duty": "Support"},
        {"slot": 1, "pos": "DL", "x": 0.22, "y": 0.14, "default_role": "Wing-Back", "default_duty": "Support"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.38, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.62, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "DR", "x": 0.22, "y": 0.86, "default_role": "Wing-Back", "default_duty": "Support"},
        {"slot": 5, "pos": "DM", "x": 0.38, "y": 0.36, "default_role": "Deep-Lying Playmaker", "default_duty": "Defend"},
        {"slot": 6, "pos": "DM", "x": 0.38, "y": 0.64, "default_role": "Ball-Winning Midfielder", "default_duty": "Support"},
        {"slot": 7, "pos": "AML", "x": 0.64, "y": 0.18, "default_role": "Inside Forward", "default_duty": "Attack"},
        {"slot": 8, "pos": "AMC", "x": 0.62, "y": 0.50, "default_role": "Advanced Playmaker", "default_duty": "Support"},
        {"slot": 9, "pos": "AMR", "x": 0.64, "y": 0.82, "default_role": "Inverted Winger", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.80, "y": 0.50, "default_role": "Advanced Forward", "default_duty": "Attack"},
    ],
    "4-3-3 DM Wide": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Sweeper Keeper", "default_duty": "Support"},
        {"slot": 1, "pos": "DL", "x": 0.22, "y": 0.14, "default_role": "Wing-Back", "default_duty": "Attack"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.38, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.62, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "DR", "x": 0.22, "y": 0.86, "default_role": "Inverted Wing-Back", "default_duty": "Support"},
        {"slot": 5, "pos": "DM", "x": 0.36, "y": 0.50, "default_role": "Deep-Lying Playmaker", "default_duty": "Defend"},
        {"slot": 6, "pos": "MC", "x": 0.52, "y": 0.30, "default_role": "Mezzala", "default_duty": "Attack"},
        {"slot": 7, "pos": "MC", "x": 0.52, "y": 0.70, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 8, "pos": "AML", "x": 0.70, "y": 0.18, "default_role": "Inside Forward", "default_duty": "Attack"},
        {"slot": 9, "pos": "AMR", "x": 0.70, "y": 0.82, "default_role": "Winger", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.81, "y": 0.50, "default_role": "Pressing Forward", "default_duty": "Attack"},
    ],
    "4-4-2": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Goalkeeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DL", "x": 0.22, "y": 0.14, "default_role": "Full-Back", "default_duty": "Support"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.38, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.62, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "DR", "x": 0.22, "y": 0.86, "default_role": "Full-Back", "default_duty": "Support"},
        {"slot": 5, "pos": "ML", "x": 0.48, "y": 0.15, "default_role": "Winger", "default_duty": "Attack"},
        {"slot": 6, "pos": "MC", "x": 0.46, "y": 0.38, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 7, "pos": "MC", "x": 0.46, "y": 0.62, "default_role": "Deep-Lying Playmaker", "default_duty": "Defend"},
        {"slot": 8, "pos": "MR", "x": 0.48, "y": 0.85, "default_role": "Inverted Winger", "default_duty": "Support"},
        {"slot": 9, "pos": "ST", "x": 0.78, "y": 0.37, "default_role": "Deep-Lying Forward", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.81, "y": 0.63, "default_role": "Advanced Forward", "default_duty": "Attack"},
    ],
    "4-4-2 Diamond": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Sweeper Keeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DL", "x": 0.24, "y": 0.14, "default_role": "Wing-Back", "default_duty": "Attack"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.38, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.62, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "DR", "x": 0.24, "y": 0.86, "default_role": "Wing-Back", "default_duty": "Attack"},
        {"slot": 5, "pos": "DM", "x": 0.35, "y": 0.50, "default_role": "Anchor Man", "default_duty": "Defend"},
        {"slot": 6, "pos": "MC", "x": 0.50, "y": 0.30, "default_role": "Carrilero", "default_duty": "Support"},
        {"slot": 7, "pos": "MC", "x": 0.50, "y": 0.70, "default_role": "Mezzala", "default_duty": "Support"},
        {"slot": 8, "pos": "AMC", "x": 0.65, "y": 0.50, "default_role": "Advanced Playmaker", "default_duty": "Attack"},
        {"slot": 9, "pos": "ST", "x": 0.80, "y": 0.37, "default_role": "Pressing Forward", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.82, "y": 0.63, "default_role": "Advanced Forward", "default_duty": "Attack"},
    ],
    "4-2-4 Attacking": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Sweeper Keeper", "default_duty": "Support"},
        {"slot": 1, "pos": "DL", "x": 0.22, "y": 0.14, "default_role": "Full-Back", "default_duty": "Support"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.38, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.62, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "DR", "x": 0.22, "y": 0.86, "default_role": "Full-Back", "default_duty": "Support"},
        {"slot": 5, "pos": "MC", "x": 0.44, "y": 0.37, "default_role": "Deep-Lying Playmaker", "default_duty": "Defend"},
        {"slot": 6, "pos": "MC", "x": 0.44, "y": 0.63, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 7, "pos": "AML", "x": 0.72, "y": 0.14, "default_role": "Inside Forward", "default_duty": "Attack"},
        {"slot": 8, "pos": "AMR", "x": 0.72, "y": 0.86, "default_role": "Winger", "default_duty": "Attack"},
        {"slot": 9, "pos": "ST", "x": 0.80, "y": 0.37, "default_role": "Deep-Lying Forward", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.82, "y": 0.63, "default_role": "Poacher", "default_duty": "Attack"},
    ],
    "3-5-2": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Sweeper Keeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DC", "x": 0.20, "y": 0.24, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 2, "pos": "DC", "x": 0.18, "y": 0.50, "default_role": "Libero", "default_duty": "Support"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.76, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "WBL", "x": 0.42, "y": 0.12, "default_role": "Complete Wing-Back", "default_duty": "Support"},
        {"slot": 5, "pos": "DM", "x": 0.36, "y": 0.50, "default_role": "Anchor Man", "default_duty": "Defend"},
        {"slot": 6, "pos": "MC", "x": 0.54, "y": 0.33, "default_role": "Mezzala", "default_duty": "Support"},
        {"slot": 7, "pos": "MC", "x": 0.54, "y": 0.67, "default_role": "Advanced Playmaker", "default_duty": "Attack"},
        {"slot": 8, "pos": "WBR", "x": 0.42, "y": 0.88, "default_role": "Complete Wing-Back", "default_duty": "Support"},
        {"slot": 9, "pos": "ST", "x": 0.79, "y": 0.38, "default_role": "Pressing Forward", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.81, "y": 0.62, "default_role": "Poacher", "default_duty": "Attack"},
    ],
    "3-4-2-1 Box": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Sweeper Keeper", "default_duty": "Support"},
        {"slot": 1, "pos": "DC", "x": 0.20, "y": 0.24, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 2, "pos": "DC", "x": 0.18, "y": 0.50, "default_role": "Central Defender", "default_duty": "Cover"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.76, "default_role": "Ball-Playing Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "WBL", "x": 0.44, "y": 0.12, "default_role": "Wing-Back", "default_duty": "Attack"},
        {"slot": 5, "pos": "DM", "x": 0.40, "y": 0.38, "default_role": "Deep-Lying Playmaker", "default_duty": "Defend"},
        {"slot": 6, "pos": "DM", "x": 0.40, "y": 0.62, "default_role": "Ball-Winning Midfielder", "default_duty": "Support"},
        {"slot": 7, "pos": "WBR", "x": 0.44, "y": 0.88, "default_role": "Wing-Back", "default_duty": "Attack"},
        {"slot": 8, "pos": "AMC", "x": 0.64, "y": 0.35, "default_role": "Shadow Striker", "default_duty": "Attack"},
        {"slot": 9, "pos": "AMC", "x": 0.64, "y": 0.65, "default_role": "Advanced Playmaker", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.82, "y": 0.50, "default_role": "Complete Forward", "default_duty": "Attack"},
    ],
    "5-3-2 Wing-Backs": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Goalkeeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "WBL", "x": 0.30, "y": 0.12, "default_role": "Wing-Back", "default_duty": "Support"},
        {"slot": 2, "pos": "DC", "x": 0.19, "y": 0.30, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.17, "y": 0.50, "default_role": "Central Defender", "default_duty": "Cover"},
        {"slot": 4, "pos": "DC", "x": 0.19, "y": 0.70, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 5, "pos": "WBR", "x": 0.30, "y": 0.88, "default_role": "Wing-Back", "default_duty": "Support"},
        {"slot": 6, "pos": "MC", "x": 0.46, "y": 0.28, "default_role": "Ball-Winning Midfielder", "default_duty": "Defend"},
        {"slot": 7, "pos": "MC", "x": 0.44, "y": 0.50, "default_role": "Deep-Lying Playmaker", "default_duty": "Support"},
        {"slot": 8, "pos": "MC", "x": 0.46, "y": 0.72, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 9, "pos": "ST", "x": 0.79, "y": 0.38, "default_role": "Target Forward", "default_duty": "Support"},
        {"slot": 10, "pos": "ST", "x": 0.81, "y": 0.62, "default_role": "Advanced Forward", "default_duty": "Attack"},
    ],
    "4-1-4-1": [
        {"slot": 0, "pos": "GK", "x": 0.06, "y": 0.50, "default_role": "Goalkeeper", "default_duty": "Defend"},
        {"slot": 1, "pos": "DL", "x": 0.22, "y": 0.14, "default_role": "Full-Back", "default_duty": "Defend"},
        {"slot": 2, "pos": "DC", "x": 0.20, "y": 0.38, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 3, "pos": "DC", "x": 0.20, "y": 0.62, "default_role": "Central Defender", "default_duty": "Defend"},
        {"slot": 4, "pos": "DR", "x": 0.22, "y": 0.86, "default_role": "Full-Back", "default_duty": "Defend"},
        {"slot": 5, "pos": "DM", "x": 0.34, "y": 0.50, "default_role": "Anchor Man", "default_duty": "Defend"},
        {"slot": 6, "pos": "ML", "x": 0.52, "y": 0.15, "default_role": "Wide Midfielder", "default_duty": "Support"},
        {"slot": 7, "pos": "MC", "x": 0.50, "y": 0.38, "default_role": "Box-to-Box Midfielder", "default_duty": "Support"},
        {"slot": 8, "pos": "MC", "x": 0.50, "y": 0.62, "default_role": "Advanced Playmaker", "default_duty": "Attack"},
        {"slot": 9, "pos": "MR", "x": 0.52, "y": 0.85, "default_role": "Winger", "default_duty": "Attack"},
        {"slot": 10, "pos": "ST", "x": 0.80, "y": 0.50, "default_role": "Complete Forward", "default_duty": "Attack"},
    ],
}

TACTICAL_PRESETS = {
    "Scottish Passing Game (1908)": {
        "description": "Pioneering short-passing combination football — triangles, wall passes, and intelligent off-ball runs.",
        "mentality": "Positive", "tempo": 3, "passing_directness": 1, "pressing_intensity": 3,
        "defensive_line": 4, "width": 3, "counter_press": False, "counter_attack": False,
        "work_ball_into_box": True, "play_out_of_defence": True,
    },
    "English Kick-and-Rush (1908)": {
        "description": "Direct Edwardian vertical football — long diagonal balls into the channels, physical duels, and early crosses.",
        "mentality": "Attacking", "tempo": 5, "passing_directness": 5, "pressing_intensity": 3,
        "defensive_line": 3, "width": 5, "counter_press": False, "counter_attack": True,
        "work_ball_into_box": False, "play_out_of_defence": False,
    },
    "Gegenpress": {
        "description": "Win the ball high up the pitch with relentless counter-pressing and rapid vertical transitions.",
        "mentality": "Positive", "tempo": 5, "passing_directness": 3, "pressing_intensity": 5,
        "defensive_line": 5, "width": 3, "counter_press": True, "counter_attack": True,
        "work_ball_into_box": False, "play_out_of_defence": True,
    },
    "Tiki-Taka": {
        "description": "Dominate possession through short passing triangles, patience, and technical supremacy.",
        "mentality": "Positive", "tempo": 2, "passing_directness": 1, "pressing_intensity": 4,
        "defensive_line": 4, "width": 2, "counter_press": True, "counter_attack": False,
        "work_ball_into_box": True, "play_out_of_defence": True,
    },
    "Vertical Tiki-Taka": {
        "description": "Sharp, incisive short combinations aimed directly through central half-spaces.",
        "mentality": "Positive", "tempo": 4, "passing_directness": 2, "pressing_intensity": 4,
        "defensive_line": 4, "width": 2, "counter_press": True, "counter_attack": True,
        "work_ball_into_box": True, "play_out_of_defence": True,
    },
    "Control Possession": {
        "description": "Balanced possession football that controls the tempo and probes patiently for openings.",
        "mentality": "Positive", "tempo": 3, "passing_directness": 2, "pressing_intensity": 3,
        "defensive_line": 4, "width": 3, "counter_press": True, "counter_attack": False,
        "work_ball_into_box": True, "play_out_of_defence": True,
    },
    "Total Football": {
        "description": "Fluid positional interchanges, high defensive line, aggressive pressing, and full-team attacking.",
        "mentality": "Attacking", "tempo": 4, "passing_directness": 2, "pressing_intensity": 5,
        "defensive_line": 5, "width": 4, "counter_press": True, "counter_attack": False,
        "work_ball_into_box": True, "play_out_of_defence": True,
    },
    "Fluid Counter-Attack": {
        "description": "Absorb pressure in a compact block before exploding forward at high speed on turnovers.",
        "mentality": "Cautious", "tempo": 4, "passing_directness": 4, "pressing_intensity": 2,
        "defensive_line": 2, "width": 3, "counter_press": False, "counter_attack": True,
        "work_ball_into_box": False, "play_out_of_defence": False,
    },
    "Wing Play": {
        "description": "Stretch the opposition horizontally and overload the flanks with early crosses.",
        "mentality": "Balanced", "tempo": 4, "passing_directness": 4, "pressing_intensity": 3,
        "defensive_line": 3, "width": 5, "counter_press": False, "counter_attack": True,
        "work_ball_into_box": False, "play_out_of_defence": False,
    },
    "Catenaccio": {
        "description": "Ultra-disciplined low block focused on shutting down space and nicking goals on the break.",
        "mentality": "Defensive", "tempo": 2, "passing_directness": 4, "pressing_intensity": 1,
        "defensive_line": 1, "width": 2, "counter_press": False, "counter_attack": True,
        "work_ball_into_box": False, "play_out_of_defence": False,
    },
    "Route One": {
        "description": "Bypass midfield entirely with direct aerial passes to a physical target forward.",
        "mentality": "Balanced", "tempo": 4, "passing_directness": 5, "pressing_intensity": 2,
        "defensive_line": 2, "width": 4, "counter_press": False, "counter_attack": True,
        "work_ball_into_box": False, "play_out_of_defence": False,
    },
}

MENTALITY_LEVELS = [
    "Very Defensive", "Defensive", "Cautious", "Balanced", "Positive", "Attacking", "Very Attacking"
]

TOUCHLINE_SHOUTS = [
    {"id": "encourage", "label": "Encourage", "effect": "Boosts morale when drawing or trailing narrowly."},
    {"id": "demand_more", "label": "Demand More", "effect": "Raises focus & work rate when underperforming."},
    {"id": "praise", "label": "Praise", "effect": "Rewards players when leading comfortably."},
    {"id": "fire_up", "label": "Fire Up", "effect": "Boosts aggression & pressing intensity temporarily."},
    {"id": "calm_down", "label": "Calm Down", "effect": "Improves composure and reduces reckless fouls."},
    {"id": "concentrate", "label": "Concentrate", "effect": "Tightens defensive focus late in tight games."},
]

PLAYER_TRAITS_CATALOG = [
    "Places Shots", "Shoots With Power", "Curls Ball", "Tries First Time Shots",
    "Tries Killer Balls Often", "Dictates Tempo", "Plays One-Twos", "Moves Into Channels",
    "Likes to Beat Offside Trap", "Arrives Late in Opponent's Area",
    "Cuts Inside From Both Wings", "Runs With Ball Often", "Knocks Ball Past Opponent",
    "Switches Ball to Other Flank", "Marks Opponent Tightly", "Dives Into Tackles",
    "Stays Back At All Times", "Gets Forward Whenever Possible", "Comes Deep to Get Ball",
    "Attempts Overhead Kicks", "Hits Free Kicks With Power", "Long Flat Bullet Throw",
]

TRAINING_FOCUSES = [
    "Balanced", "Finishing", "Playmaking", "Wing Play",
    "Defending", "Physical", "Goalkeeping", "Mental & Vision"
]

# Contract Support Perks / Non-Playing-Time Conditions (reduce wage demands & boost morale)
CONTRACT_PERKS = [
    {"id": "club_house", "label": "Club Cottage / House Support", "cost": 35000, "wage_discount": 0.08, "morale_bonus": 6, "desc": "Club provides a comfortable family house near the training ground."},
    {"id": "rail_pass", "label": "Family Rail & Travel Pass", "cost": 12000, "wage_discount": 0.03, "morale_bonus": 3, "desc": "First-class steam rail tickets for family visits across the country."},
    {"id": "benefit_match", "label": "Testimonial / Benefit Match Clause", "cost": 20000, "wage_discount": 0.05, "morale_bonus": 5, "desc": "Guaranteed club benefit match proceeds after 5 years of loyal service."},
    {"id": "language_tutor", "label": "Language & Education Tutor", "cost": 15000, "wage_discount": 0.04, "morale_bonus": 5, "desc": "Private tutor to speed up adaptation & boost Team Chemistry faster."},
    {"id": "private_physio", "label": "Personal Recovery & Physio Care", "cost": 25000, "wage_discount": 0.04, "morale_bonus": 4, "desc": "Dedicated post-match massage & hydrotherapy care."},
]

# Detailed Injury & Rehabilitation Catalog (with psychological & sharpness impact)
INJURY_CATALOG = [
    {"type": "Dead Leg / Heavy Knock", "severity": "minor", "min_days": 4, "max_days": 9, "morale_hit": 4, "sharpness_drop": 8, "note": "Painful bruising from heavy tackle; light jogging resumes quickly."},
    {"type": "Hamstring Strain", "severity": "moderate", "min_days": 14, "max_days": 28, "morale_hit": 10, "sharpness_drop": 22, "note": "Sprinting restricted during rehab; rushing back risks recurrence."},
    {"type": "Ankle Ligament Sprain", "severity": "moderate", "min_days": 18, "max_days": 35, "morale_hit": 12, "sharpness_drop": 26, "note": "Often caused by waterlogged muddy turf; requires balance rehab."},
    {"type": "Bruised Ribs", "severity": "minor", "min_days": 7, "max_days": 14, "morale_hit": 6, "sharpness_drop": 12, "note": "Physical aerial collision; player remains frustrated on sidelines."},
    {"type": "Torn Calf Muscle", "severity": "moderate", "min_days": 24, "max_days": 42, "morale_hit": 15, "sharpness_drop": 32, "note": "Noticeable dip in confidence and match rhythm upon return."},
    {"type": "Twisted Knee", "severity": "severe", "min_days": 45, "max_days": 85, "morale_hit": 22, "sharpness_drop": 42, "note": "Long rehabilitation; player feels anxious about losing sharpness & form."},
    {"type": "Cruciate Ligament Damage", "severity": "severe", "min_days": 120, "max_days": 190, "morale_hit": 30, "sharpness_drop": 55, "note": "Major setback requiring patient multi-phase rehabilitation and psychological support."},
]

# Default Staff Delegation Config
DEFAULT_DELEGATION = {
    "preset": "Full Control Manager",
    "training": "user",           # 'user' or 'assistant'
    "youth_contracts": "user",    # 'user' or 'assistant'
    "press_conferences": "user",  # 'user' or 'assistant'
    "scouting": "user",           # 'user' or 'assistant'
    "matchday_tactics": "user",   # 'user' or 'assistant'
}

DELEGATION_PRESETS = {
    "Full Control Manager": {
        "training": "user", "youth_contracts": "user", "press_conferences": "user",
        "scouting": "user", "matchday_tactics": "user",
    },
    "Pure Tactical Coach": {
        "training": "assistant", "youth_contracts": "assistant", "press_conferences": "assistant",
        "scouting": "assistant", "matchday_tactics": "user",
    },
    "Director of Football": {
        "training": "assistant", "youth_contracts": "user", "press_conferences": "user",
        "scouting": "user", "matchday_tactics": "assistant",
    },
}

# 1908 Weather & Heavy Leather Ball Conditions (affect stamina drain, ball speed & passing accuracy)
WEATHER_CONDITIONS = [
    {"id": "dry", "label": "Dry & Firm Turf", "stamina_mult": 1.00, "pass_penalty": 0.00, "ball_drag": 1.00, "weight": 35},
    {"id": "overcast", "label": "Overcast & Breezy", "stamina_mult": 1.05, "pass_penalty": 0.02, "ball_drag": 0.97, "weight": 25},
    {"id": "drizzle", "label": "Steady Drizzle (Wet Leather Ball)", "stamina_mult": 1.15, "pass_penalty": 0.05, "ball_drag": 0.92, "weight": 18},
    {"id": "muddy_rain", "label": "Heavy Rain & Muddy Pitch (1908 Waterlogged Ball)", "stamina_mult": 1.32, "pass_penalty": 0.09, "ball_drag": 0.85, "weight": 14},
    {"id": "fog", "label": "Thick Industrial Fog", "stamina_mult": 1.08, "pass_penalty": 0.07, "ball_drag": 0.95, "weight": 8},
]

# Unique Skills catalog with genuine 2D match engine modifiers
UNIQUE_SKILLS_EFFECTS = {
    "Meta Vision": {"vision_bonus": 8, "pass_bonus": 0.06, "desc": "Scans the entire pitch continuously to predict space before it opens."},
    "Direct Shot": {"shot_bonus": 0.09, "first_time": True, "desc": "Strikes moving passes cleanly on the first touch without trapping."},
    "Kaiser Impact": {"shot_bonus": 0.11, "range_bonus": 0.04, "desc": "Fastest leg-swing velocity in world football, rifling shots past keepers."},
    "Godspeed Wing": {"speed_bonus": 0.006, "dribble_bonus": 0.07, "desc": "Explosive flank burst leaving full-backs stranded in open space."},
    "Trapping Genius": {"first_touch_bonus": 10, "shot_bonus": 0.07, "desc": "Kills impossible aerial passes dead on the boot in a single motion."},
    "Bird's-Eye View": {"vision_bonus": 9, "pass_bonus": 0.07, "desc": "Panoramic spatial command from full-back or midfield, orchestrating triangles."},
    "Drive Shot": {"shot_bonus": 0.09, "range_bonus": 0.06, "desc": "Heavy topspin long-range strike that dips viciously under the crossbar."},
    "Tiger Shot": {"shot_bonus": 0.10, "range_bonus": 0.05, "desc": "Ferocious low-driven power shot that overwhelms defenders and keepers."},
    "SGGK Command": {"gk_bonus": 0.10, "desc": "Super Great Goal Keeper — reads long-range efforts and commands the box."},
    "Welsh Wizard Dribble": {"dribble_bonus": 0.09, "pass_bonus": 0.04, "desc": "Billy Meredith's legendary touchline weaving and pinpoint crossing."},
    "Union Captain's Grit": {"tackle_bonus": 0.08, "morale_aura": 4, "desc": "Charlie Roberts's fearless half-back leadership rallying teammates in mud & rain."},
    "Bloomer's Clinical Eye": {"shot_bonus": 0.10, "desc": "Steve Bloomer's uncanny instinct for low angled finishes across the keeper."},
    "Gentleman's Aerial Timing": {"shot_bonus": 0.08, "desc": "Vivian Woodward's graceful movement and precision heading in the box."},
    "Pioneer Sweeper Rush": {"gk_bonus": 0.09, "desc": "Leigh Roose's audacious rushing out of the penalty area to intercept attacks."},
    "Pichichi Box Instinct": {"shot_bonus": 0.09, "desc": "Electric close-range poaching and razor-sharp anticipation inside the 6-yard box."},
    "Net-Breaker Volley": {"shot_bonus": 0.09, "range_bonus": 0.04, "desc": "Paulino Alcantara's legendary thunderbolt striking from anywhere near the box."},
    "Son of God Composure": {"tackle_bonus": 0.08, "pass_bonus": 0.05, "desc": "Renzo De Vecchi's calm, effortless ball-playing defence from teenage years."},
    "Divine Zamora Reflex": {"gk_bonus": 0.10, "desc": "Acrobatic one-on-one shot stopping and commanding presence."},
    "El Tigre Samba": {"dribble_bonus": 0.09, "shot_bonus": 0.07, "desc": "Arthur Friedenreich's dazzling early Brazilian feints and clinical finishing."},
}
