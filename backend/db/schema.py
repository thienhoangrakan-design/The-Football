"""SQLite database schema for The Football (1908 Era + 1-100 Attributes + Blind Scouting + Negotiations + Interviews)."""

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS game_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS nations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    code TEXT NOT NULL UNIQUE,
    confederation TEXT NOT NULL DEFAULT 'UEFA',
    reputation INTEGER NOT NULL DEFAULT 150
);

CREATE TABLE IF NOT EXISTS competitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    short_name TEXT NOT NULL,
    nation_id INTEGER REFERENCES nations(id),
    comp_type TEXT NOT NULL, -- 'league', 'domestic_cup', 'continental_cl', 'continental_el'
    tier INTEGER NOT NULL DEFAULT 1,
    reputation INTEGER NOT NULL DEFAULT 150,
    promotion_spots INTEGER NOT NULL DEFAULT 0,
    relegation_spots INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS clubs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    short_name TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'London',
    founded_year INTEGER NOT NULL DEFAULT 1885,
    manager_name TEXT NOT NULL DEFAULT 'Club Secretary',
    nation_id INTEGER NOT NULL REFERENCES nations(id),
    league_id INTEGER NOT NULL REFERENCES competitions(id),
    primary_color TEXT NOT NULL DEFAULT '#1d4ed8',
    secondary_color TEXT NOT NULL DEFAULT '#ffffff',
    reputation INTEGER NOT NULL DEFAULT 100,
    stadium_name TEXT NOT NULL DEFAULT 'Municipal Ground',
    stadium_capacity INTEGER NOT NULL DEFAULT 25000,
    balance INTEGER NOT NULL DEFAULT 15000000,
    transfer_budget INTEGER NOT NULL DEFAULT 5000000,
    wage_budget INTEGER NOT NULL DEFAULT 250000,
    youth_rating INTEGER NOT NULL DEFAULT 12,
    academy_facilities INTEGER NOT NULL DEFAULT 12,
    training_facilities INTEGER NOT NULL DEFAULT 12,
    board_confidence INTEGER NOT NULL DEFAULT 68,
    board_expectation TEXT NOT NULL DEFAULT 'Mid-Table Finish',
    honors_json TEXT NOT NULL DEFAULT '[]',
    history_text TEXT NOT NULL DEFAULT '',
    tactic_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    alt_first_name TEXT NOT NULL DEFAULT '',
    alt_last_name TEXT NOT NULL DEFAULT '',
    common_name TEXT,
    nation_id INTEGER NOT NULL REFERENCES nations(id),
    club_id INTEGER REFERENCES clubs(id),
    parent_club_id INTEGER REFERENCES clubs(id),
    loan_expiry TEXT NOT NULL DEFAULT '',
    loan_fee INTEGER NOT NULL DEFAULT 0,
    loan_wage_pct INTEGER NOT NULL DEFAULT 100,
    loan_option_to_buy INTEGER NOT NULL DEFAULT 0,
    loan_listed INTEGER NOT NULL DEFAULT 0,
    squad_status TEXT NOT NULL DEFAULT 'senior', -- 'senior', 'u18', 'u15', 'free_agent'
    age INTEGER NOT NULL,
    dob TEXT NOT NULL,
    height_cm INTEGER NOT NULL DEFAULT 178,
    preferred_foot TEXT NOT NULL DEFAULT 'Right',
    primary_position TEXT NOT NULL,
    secondary_positions TEXT NOT NULL DEFAULT '',
    ca INTEGER NOT NULL DEFAULT 100,
    pa INTEGER NOT NULL DEFAULT 120,
    reputation INTEGER NOT NULL DEFAULT 80,
    market_value INTEGER NOT NULL DEFAULT 500000,
    wage INTEGER NOT NULL DEFAULT 5000,
    contract_expiry TEXT NOT NULL DEFAULT '1911-06-30',
    release_clause INTEGER NOT NULL DEFAULT 0,
    retained_status TEXT NOT NULL DEFAULT 'contracted', -- 'contracted', 'retained', 'released'
    on_strike INTEGER NOT NULL DEFAULT 0,
    transfer_listed INTEGER NOT NULL DEFAULT 0,
    asking_price INTEGER NOT NULL DEFAULT 0,
    morale INTEGER NOT NULL DEFAULT 72,
    fitness INTEGER NOT NULL DEFAULT 95,
    sharpness INTEGER NOT NULL DEFAULT 85,
    form_score INTEGER NOT NULL DEFAULT 68,
    recent_ratings_json TEXT NOT NULL DEFAULT '[]',
    tactical_familiarity INTEGER NOT NULL DEFAULT 74,
    team_chemistry INTEGER NOT NULL DEFAULT 76,
    injury_days INTEGER NOT NULL DEFAULT 0,
    injury_total_days INTEGER NOT NULL DEFAULT 0,
    injury_type TEXT NOT NULL DEFAULT '',
    injury_severity TEXT NOT NULL DEFAULT '',
    rehab_phase TEXT NOT NULL DEFAULT 'fit', -- 'fit', 'acute', 'rehab', 'match_sharpness'
    contract_perks_json TEXT NOT NULL DEFAULT '[]',
    goal_bonus INTEGER NOT NULL DEFAULT 0,
    appearance_bonus INTEGER NOT NULL DEFAULT 0,
    training_focus TEXT NOT NULL DEFAULT 'Balanced',
    origin_pack TEXT NOT NULL DEFAULT 'procedural',
    pack_notes TEXT NOT NULL DEFAULT '',
    press_report TEXT NOT NULL DEFAULT '',
    traits_json TEXT NOT NULL DEFAULT '[]',
    unique_skills_json TEXT NOT NULL DEFAULT '[]',

    -- Technical (14) — 1 to 100 detailed scale
    corners INTEGER NOT NULL DEFAULT 50,
    crossing INTEGER NOT NULL DEFAULT 50,
    dribbling INTEGER NOT NULL DEFAULT 50,
    finishing INTEGER NOT NULL DEFAULT 50,
    first_touch INTEGER NOT NULL DEFAULT 50,
    free_kick INTEGER NOT NULL DEFAULT 50,
    heading INTEGER NOT NULL DEFAULT 50,
    long_shots INTEGER NOT NULL DEFAULT 50,
    long_throws INTEGER NOT NULL DEFAULT 50,
    marking INTEGER NOT NULL DEFAULT 50,
    passing INTEGER NOT NULL DEFAULT 50,
    penalty_taking INTEGER NOT NULL DEFAULT 50,
    tackling INTEGER NOT NULL DEFAULT 50,
    technique INTEGER NOT NULL DEFAULT 50,

    -- Mental (14) — 1 to 100 detailed scale
    aggression INTEGER NOT NULL DEFAULT 50,
    anticipation INTEGER NOT NULL DEFAULT 50,
    bravery INTEGER NOT NULL DEFAULT 50,
    composure INTEGER NOT NULL DEFAULT 50,
    concentration INTEGER NOT NULL DEFAULT 50,
    decisions INTEGER NOT NULL DEFAULT 50,
    determination INTEGER NOT NULL DEFAULT 50,
    flair INTEGER NOT NULL DEFAULT 50,
    leadership INTEGER NOT NULL DEFAULT 50,
    off_the_ball INTEGER NOT NULL DEFAULT 50,
    positioning INTEGER NOT NULL DEFAULT 50,
    teamwork INTEGER NOT NULL DEFAULT 50,
    vision INTEGER NOT NULL DEFAULT 50,
    work_rate INTEGER NOT NULL DEFAULT 50,

    -- Physical (8) — 1 to 100 detailed scale
    acceleration INTEGER NOT NULL DEFAULT 50,
    agility INTEGER NOT NULL DEFAULT 50,
    balance INTEGER NOT NULL DEFAULT 50,
    jumping_reach INTEGER NOT NULL DEFAULT 50,
    natural_fitness INTEGER NOT NULL DEFAULT 50,
    pace INTEGER NOT NULL DEFAULT 50,
    stamina INTEGER NOT NULL DEFAULT 50,
    strength INTEGER NOT NULL DEFAULT 50,

    -- Goalkeeping (4) — 1 to 100 detailed scale
    gk_reflexes INTEGER NOT NULL DEFAULT 20,
    gk_handling INTEGER NOT NULL DEFAULT 20,
    gk_one_on_ones INTEGER NOT NULL DEFAULT 20,
    gk_aerial_reach INTEGER NOT NULL DEFAULT 20,

    -- Season Stats
    apps INTEGER NOT NULL DEFAULT 0,
    goals INTEGER NOT NULL DEFAULT 0,
    assists INTEGER NOT NULL DEFAULT 0,
    xg_total REAL NOT NULL DEFAULT 0.0,
    shots_total INTEGER NOT NULL DEFAULT 0,
    shots_on_target INTEGER NOT NULL DEFAULT 0,
    rating_sum REAL NOT NULL DEFAULT 0.0,
    yellow_cards INTEGER NOT NULL DEFAULT 0,
    red_cards INTEGER NOT NULL DEFAULT 0,
    minutes_played INTEGER NOT NULL DEFAULT 0,
    clean_sheets INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fixtures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    season_year INTEGER NOT NULL,
    competition_id INTEGER NOT NULL REFERENCES competitions(id),
    round_name TEXT NOT NULL DEFAULT 'League',
    matchday INTEGER NOT NULL DEFAULT 1,
    match_date TEXT NOT NULL,
    home_club_id INTEGER NOT NULL REFERENCES clubs(id),
    away_club_id INTEGER NOT NULL REFERENCES clubs(id),
    played INTEGER NOT NULL DEFAULT 0,
    home_goals INTEGER NOT NULL DEFAULT 0,
    away_goals INTEGER NOT NULL DEFAULT 0,
    home_xg REAL NOT NULL DEFAULT 0.0,
    away_xg REAL NOT NULL DEFAULT 0.0,
    home_shots INTEGER NOT NULL DEFAULT 0,
    away_shots INTEGER NOT NULL DEFAULT 0,
    home_possession REAL NOT NULL DEFAULT 50.0,
    away_possession REAL NOT NULL DEFAULT 50.0,
    weather TEXT NOT NULL DEFAULT 'Dry & Firm Turf',
    stats_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS match_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fixture_id INTEGER NOT NULL REFERENCES fixtures(id),
    minute INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    club_id INTEGER NOT NULL REFERENCES clubs(id),
    player_id INTEGER REFERENCES players(id),
    assist_player_id INTEGER REFERENCES players(id),
    x REAL NOT NULL DEFAULT 0.5,
    y REAL NOT NULL DEFAULT 0.5,
    xg REAL NOT NULL DEFAULT 0.0,
    outcome TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS inbox_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    msg_date TEXT NOT NULL,
    sender TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'news',
    is_read INTEGER NOT NULL DEFAULT 0,
    related_id INTEGER
);

-- 1908 Blind Scouting (Train Travel + Postal Report Delay)
CREATE TABLE IF NOT EXISTS scout_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL REFERENCES players(id),
    dispatched_date TEXT NOT NULL,
    arrival_date TEXT NOT NULL,
    travel_cost INTEGER NOT NULL DEFAULT 500,
    transport_mode TEXT NOT NULL DEFAULT 'Steam Train',
    status TEXT NOT NULL DEFAULT 'in_transit', -- 'in_transit', 'completed'
    report_text TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS scouted_players (
    player_id INTEGER PRIMARY KEY REFERENCES players(id),
    scouted_date TEXT NOT NULL,
    knowledge_level INTEGER NOT NULL DEFAULT 100
);

-- Multi-Round Transfer & Contract Negotiations (Buy & Sell / Offer to Clubs)
CREATE TABLE IF NOT EXISTS negotiations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL REFERENCES players(id),
    buying_club_id INTEGER NOT NULL REFERENCES clubs(id),
    selling_club_id INTEGER REFERENCES clubs(id),
    direction TEXT NOT NULL DEFAULT 'buy', -- 'buy' or 'sell'
    stage TEXT NOT NULL DEFAULT 'club', -- 'club', 'agent', 'completed', 'collapsed'
    current_fee INTEGER NOT NULL DEFAULT 0,
    target_fee INTEGER NOT NULL DEFAULT 0,
    sell_on_pct INTEGER NOT NULL DEFAULT 0,
    installments INTEGER NOT NULL DEFAULT 0,
    current_wage INTEGER NOT NULL DEFAULT 0,
    target_wage INTEGER NOT NULL DEFAULT 0,
    agent_fee INTEGER NOT NULL DEFAULT 0,
    contract_years INTEGER NOT NULL DEFAULT 3,
    signing_bonus INTEGER NOT NULL DEFAULT 0,
    goal_bonus INTEGER NOT NULL DEFAULT 0,
    appearance_bonus INTEGER NOT NULL DEFAULT 0,
    perks_json TEXT NOT NULL DEFAULT '[]',
    patience INTEGER NOT NULL DEFAULT 100,
    round_num INTEGER NOT NULL DEFAULT 1,
    history_json TEXT NOT NULL DEFAULT '[]',
    created_date TEXT NOT NULL
);

-- Press Conferences & Special Event Interviews (Preset + Free-Text AI Evaluation)
CREATE TABLE IF NOT EXISTS interviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_date TEXT NOT NULL,
    event_type TEXT NOT NULL, -- 'signing', 'union_strike', 'match_hype', 'academy', 'board'
    title TEXT NOT NULL,
    journalist TEXT NOT NULL,
    question TEXT NOT NULL,
    options_json TEXT NOT NULL DEFAULT '[]',
    related_player_id INTEGER REFERENCES players(id),
    answered INTEGER NOT NULL DEFAULT 0,
    user_answer TEXT NOT NULL DEFAULT '',
    ai_reaction TEXT NOT NULL DEFAULT '',
    impact_summary TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS season_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    season_year INTEGER NOT NULL,
    competition_id INTEGER NOT NULL REFERENCES competitions(id),
    champion_club_id INTEGER REFERENCES clubs(id),
    runner_up_club_id INTEGER REFERENCES clubs(id),
    top_scorer_id INTEGER REFERENCES players(id),
    top_scorer_goals INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_players_club_status ON players(club_id, squad_status);
CREATE INDEX IF NOT EXISTS idx_players_pos ON players(primary_position);
CREATE INDEX IF NOT EXISTS idx_players_ca_pa ON players(ca DESC, pa DESC);
CREATE INDEX IF NOT EXISTS idx_players_pack ON players(origin_pack);
CREATE INDEX IF NOT EXISTS idx_players_age ON players(age);
CREATE INDEX IF NOT EXISTS idx_fixtures_date_played ON fixtures(match_date, played);
CREATE INDEX IF NOT EXISTS idx_fixtures_comp_season ON fixtures(competition_id, season_year);
CREATE INDEX IF NOT EXISTS idx_fixtures_clubs ON fixtures(home_club_id, away_club_id);
CREATE INDEX IF NOT EXISTS idx_events_fixture ON match_events(fixture_id);
CREATE INDEX IF NOT EXISTS idx_inbox_date ON inbox_messages(msg_date DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_scout_status ON scout_assignments(status, arrival_date);
CREATE INDEX IF NOT EXISTS idx_interviews_answered ON interviews(answered, id DESC);
"""
