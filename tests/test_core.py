"""Comprehensive end-to-end tests for The Football (1908 Edition, 1-100 Scale, Blind Scouting, Haggling, Interviews & API)."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.db.database import DATA_DIR, Database
from backend.engine.match_engine import LiveMatchEngine
from backend.generators.world_gen import generate_world
from backend.importers.csv_importer import import_players_from_csv
from backend.systems.interviews import answer_interview, create_union_strike_interview
from backend.systems.management import (
    counter_negotiation,
    dispatch_scout_mission,
    get_data_hub_analytics,
    is_player_scouted,
    mask_player_if_unscouted,
    offer_player_to_clubs,
    promote_or_move_player,
    release_retained_player,
    resolve_union_strike,
    start_buy_negotiation,
)
from backend.world.season_manager import advance_world, generate_season_fixtures, get_league_table


def test_1908_world_pioneers_nicknames_and_expanded_u_squads(tmp_path: Path):
    db = Database(tmp_path / "test_1908.db")
    info = generate_world(
        db=db,
        save_name="1908 Test",
        manager_name="Tester",
        season_year=1908,
        name_mode="historical",
        anime_pack_enabled=True,
        seed=1908,
    )
    assert info["clubs"] == 192
    # 192 clubs x 50 players (22 senior + 14 U18 + 14 U15) + pioneers + anime > 9,600 players!
    assert info["players"] >= 9600
    assert info["pioneer_players"] >= 25
    assert info["start_date"] == "1908-07-15"

    # Iconic nickname clubs + lore
    mnu = db.query_one("SELECT * FROM clubs WHERE short_name = 'MNU'")
    bar = db.query_one("SELECT * FROM clubs WHERE short_name = 'BAR'")
    assert mnu is not None and mnu["name"] == "The Red Devils" and mnu["city"] == "Manchester"
    assert bar is not None and bar["name"] == "Blaugrana" and bar["founded_year"] == 1899

    # Expanded U15 & U18 squads
    u15_cnt = db.query_one("SELECT COUNT(*) AS c FROM players WHERE club_id = ? AND squad_status = 'u15'", (mnu["id"],))["c"]
    u18_cnt = db.query_one("SELECT COUNT(*) AS c FROM players WHERE club_id = ? AND squad_status = 'u18'", (mnu["id"],))["c"]
    assert u15_cnt >= 14
    assert u18_cnt >= 14

    # 1908 Pioneers & 1-100 scale + Unique Skills
    roberts = db.query_one("SELECT * FROM players WHERE first_name = 'Charlie' AND last_name = 'Roberts'")
    isagi = db.query_one("SELECT * FROM players WHERE first_name = 'Yoichi' AND last_name = 'Isagi'")
    assert roberts is not None and roberts["leadership"] >= 90 and "Union Captain's Grit" in roberts["unique_skills_json"]
    assert isagi is not None and isagi["vision"] >= 90 and "Meta Vision" in isagi["unique_skills_json"]
    db.close()


def test_blind_scouting_haggling_selling_and_ai_interviews(tmp_path: Path):
    db = Database(tmp_path / "test_1908_systems.db")
    generate_world(db, "Systems Test", "Coach", season_year=1908, anime_pack_enabled=True, seed=42)
    mci = db.query_one("SELECT * FROM clubs WHERE short_name = 'MCI'")
    assert mci is not None
    db.set_meta("user_club_id", mci["id"])
    generate_season_fixtures(db, 1908)

    # 1. Blind Scouting: Steve Bloomer at DER should start unscouted with masked ranges
    bloomer = db.query_one("SELECT * FROM players WHERE first_name = 'Steve' AND last_name = 'Bloomer'")
    assert bloomer is not None
    assert not is_player_scouted(db, mci["id"], bloomer)
    masked = mask_player_if_unscouted(bloomer, False)
    assert "-" in masked["masked_attrs"]["finishing"]

    # Dispatch scout by Steam Train and advance days until letter arrives
    disp = dispatch_scout_mission(db, mci["id"], bloomer["id"])
    assert disp["ok"] is True
    for _ in range(3):
        advance_world(db, max_days=7)
        if is_player_scouted(db, mci["id"], bloomer):
            break
    assert is_player_scouted(db, mci["id"], bloomer)

    # 2. Multi-round Haggling (Ép giá) -> Club Counter -> Accept -> Agent Stage -> Sign + Unveiling Interview!
    ashito = db.query_one("SELECT * FROM players WHERE first_name = 'Ashito' AND last_name = 'Aoi'")
    assert ashito is not None
    neg = start_buy_negotiation(db, mci["id"], ashito["id"], fee=int(ashito["market_value"] * 0.78), sell_on_pct=10)
    assert neg["stage"] == "club" and neg["patience"] < 100  # Seller countered!
    # Meet softened asking price -> enters Agent stage
    neg2 = counter_negotiation(db, mci["id"], neg["id"], fee=neg["target_fee"], sell_on_pct=10)
    assert neg2["stage"] == "agent"
    # Agree agent contract -> transfer completed + unveiling interview created!
    neg3 = counter_negotiation(db, mci["id"], neg["id"], wage_offer=neg2["target_wage"], agent_fee=neg2["agent_fee"])
    assert neg3["stage"] == "completed"
    moved = db.query_one("SELECT club_id FROM players WHERE id = ?", (ashito["id"],))
    assert moved["club_id"] == mci["id"]

    # 3. AI Free-Text Interview Evaluation (Vietnamese & English!)
    iv = db.query_one("SELECT * FROM interviews WHERE event_type = 'signing' AND answered = 0")
    assert iv is not None
    ans = answer_interview(db, mci["id"], iv["id"], custom_text="Chúng tôi rất tự hào và tin tưởng vào tài năng trẻ tuyệt vời này để vô địch!")
    assert ans["ok"] is True and len(ans["ai_reaction"]) > 20

    # 4. Players' Union Strike Crisis Interview & Resolution
    u_iv_id = create_union_strike_interview(db, "1908-08-01", mci["name"], 2)
    u_ans = answer_interview(db, mci["id"], u_iv_id, custom_text="We support fair wages and calm dialogue with Charlie Roberts and the Union.")
    assert "Strike Resolved!" in u_ans["impact_summary"]
    res_u = resolve_union_strike(db, mci["id"], "concede")
    assert res_u["ok"] is True

    # 5. Offer Own Player to Clubs (Sell & Counter Higher) + Pre-Bosman Release
    own_p = db.query_one("SELECT * FROM players WHERE club_id = ? AND squad_status = 'senior' ORDER BY ca DESC LIMIT 1", (mci["id"],))
    assert own_p is not None
    off = offer_player_to_clubs(db, mci["id"], own_p["id"], asking_price=int(own_p["market_value"] * 1.05))
    assert off["ok"] is True and len(off["offers"]) >= 1
    sell_neg_id = off["offers"][0]["negotiation_id"]
    sell_done = counter_negotiation(db, mci["id"], sell_neg_id, fee=off["offers"][0]["bid"])
    assert sell_done["stage"] == "completed"

    # Pre-Bosman explicit release
    spare = db.query_one("SELECT * FROM players WHERE club_id = ? AND squad_status = 'u15' LIMIT 1", (mci["id"],))
    rel = release_retained_player(db, mci["id"], spare["id"])
    assert rel["ok"] is True
    assert db.query_one("SELECT retained_status, squad_status FROM players WHERE id = ?", (spare["id"],))["retained_status"] == "released"

    # CSV importer (1-100 scale)
    imp = import_players_from_csv(db, DATA_DIR / "templates" / "real_players_template.csv")
    assert imp["imported"] == 1
    db.close()


def test_2d_match_engine_1908_weather_and_api(tmp_path: Path):
    import backend.api.server as srv
    from run_desktop import find_free_port, start_server

    orig_saves = srv.SAVES_DIR
    srv.SAVES_DIR = tmp_path / "saves"
    srv.SAVES_DIR.mkdir(parents=True, exist_ok=True)
    port = find_free_port(18899)
    server = start_server(port)
    base = f"http://127.0.0.1:{port}"
    try:
        # Constants include 1908 formations, EN/VI/FR translations, 192 nickname clubs
        consts = json.loads(urllib.request.urlopen(f"{base}/api/meta/constants").read().decode("utf-8"))
        assert "2-3-5 Pyramid (1908)" in consts["formations"]
        assert "vi" in consts["translations"] and "fr" in consts["translations"]
        assert len(consts["club_catalog"]) == 192

        # Create 1908 career via API
        req = urllib.request.Request(
            f"{base}/api/game/new",
            data=json.dumps({
                "save_name": "Red Devils 1908",
                "manager_name": "Ernest",
                "club_short": "MNU",
                "name_mode": "historical",
                "language": "vi",
                "anime_pack_enabled": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        created = json.loads(urllib.request.urlopen(req).read().decode("utf-8"))
        assert created["ok"] is True
        assert created["state"]["season_year"] == 1908
        assert created["state"]["club"]["name"] == "The Red Devils"
        cid = created["state"]["club"]["id"]

        # Club Profile API
        prof = json.loads(urllib.request.urlopen(f"{base}/api/club/{cid}/profile").read().decode("utf-8"))
        assert prof["club"]["city"] == "Manchester" and len(prof["players"]) >= 50

        # Bi-directional Scouting Sort API (asc & desc)
        sc_asc = json.loads(urllib.request.urlopen(f"{base}/api/scouting/search?sort_by=age&sort_dir=asc").read().decode("utf-8"))
        sc_desc = json.loads(urllib.request.urlopen(f"{base}/api/scouting/search?sort_by=age&sort_dir=desc").read().decode("utf-8"))
        assert sc_asc["players"][0]["age"] <= sc_desc["players"][0]["age"]

        # Run 2D Match Engine on first fixture and verify weather + 1-100 simulation
        fx = srv.STATE.db.query_one("SELECT id FROM fixtures WHERE home_club_id = ? OR away_club_id = ? LIMIT 1", (cid, cid))
        eng = LiveMatchEngine(srv.STATE.db, fx["id"], seed=1908)
        assert eng.weather["label"]
        snap = eng.commit_to_db(user_club_id=cid)
        assert snap["finished"] is True
        dh = get_data_hub_analytics(srv.STATE.db, cid, 1908)
        assert len(dh["trend"]) == 1
    finally:
        server.should_exit = True
        if srv.STATE.db:
            srv.STATE.db.close()
            srv.STATE.db = None
        srv.SAVES_DIR = orig_saves


def test_role_fit_temp_lineup_swaps_delegation_perks_and_rehab(tmp_path: Path):
    from backend.systems.ai_clubs import calculate_contextual_valuation, run_ai_club_transfer_activity
    from backend.systems.delegation import get_delegation, run_delegated_staff_tasks, update_delegation
    from backend.systems.tactics_fit import calculate_role_suitability

    db = Database(tmp_path / "test_deep_ai.db")
    generate_world(db, "Deep AI Test", "Boss", season_year=1908, anime_pack_enabled=True, seed=2026)
    ars = db.query_one("SELECT * FROM clubs WHERE short_name = 'ARS'")
    assert ars is not None
    db.set_meta("user_club_id", ars["id"])
    generate_season_fixtures(db, 1908)

    # 1. Role Suitability: Natural Striker outranks GK for ST Advanced Forward even if GK has high CA
    st = db.query_one("SELECT * FROM players WHERE club_id = ? AND primary_position = 'ST' LIMIT 1", (ars["id"],))
    gk = db.query_one("SELECT * FROM players WHERE club_id = ? AND primary_position = 'GK' LIMIT 1", (ars["id"],))
    assert st and gk
    fit_st = calculate_role_suitability(st, "ST", "Advanced Forward", "Attack")
    fit_gk = calculate_role_suitability(gk, "ST", "Advanced Forward", "Attack")
    assert fit_st["fit_score"] > fit_gk["fit_score"] + 30

    # 2. Temporary Pre-Match Lineup does NOT overwrite saved club default tactic + Live Pitch Position Swaps
    orig_tactic = json.loads(ars["tactic_json"])
    temp_tactic = json.loads(ars["tactic_json"])
    temp_tactic["mentality"] = "Very Attacking"
    fx = db.query_one("SELECT id FROM fixtures WHERE home_club_id = ? OR away_club_id = ? LIMIT 1", (ars["id"], ars["id"]))
    eng = LiveMatchEngine(db, fx["id"], seed=111, user_club_id=ars["id"], temp_user_tactic=temp_tactic)
    user_side = "home" if eng.home_club["id"] == ars["id"] else "away"
    team = eng.home_players if user_side == "home" else eng.away_players
    swap_res = eng.swap_pitch_positions(user_side, team[-1].id, team[-2].id)
    assert "Positional Switch" in swap_res["message"]
    eng.commit_to_db(user_club_id=ars["id"])
    saved_after = json.loads(db.query_one("SELECT tactic_json FROM clubs WHERE id = ?", (ars["id"],))["tactic_json"])
    assert saved_after["mentality"] == orig_tactic["mentality"]  # Default tactic untouched!

    # 3. Staff Delegation (Pure Tactical Coach + Director of Football)
    d = update_delegation(db, {"preset": "Pure Tactical Coach"})
    assert d["training"] == "assistant" and d["matchday_tactics"] == "user"
    staff_act = run_delegated_staff_tasks(db, ars["id"], "1908-07-20")
    assert staff_act["training_tuned"] >= 1
    assert get_delegation(db)["preset"] == "Pure Tactical Coach"

    # 4. Rich Contract Terms (Duration + Club House / Rail Pass Perks + Goal Bonus — NO playing time promise)
    target = db.query_one("SELECT * FROM players WHERE first_name = 'Ashito' AND last_name = 'Aoi'")
    if target["club_id"] == ars["id"]:
        target = db.query_one("SELECT * FROM players WHERE first_name = 'Yoichi' AND last_name = 'Isagi'")
    assert target is not None
    seller = db.query_one("SELECT * FROM clubs WHERE id = ?", (target["club_id"],))
    val = calculate_contextual_valuation(db, target, seller, "1908-07-20")
    assert val["asking_price"] > 0 and len(val["factors"]) >= 1
    neg = start_buy_negotiation(db, ars["id"], target["id"], fee=val["asking_price"], sell_on_pct=5)
    assert neg["stage"] == "agent"
    # Offering club_house + rail_pass lets player accept a lower weekly wage!
    neg_done = counter_negotiation(
        db, ars["id"], neg["id"],
        wage_offer=int(neg["target_wage"] * 0.90),
        agent_fee=neg["agent_fee"],
        contract_years=5,
        goal_bonus=500,
        appearance_bonus=250,
        perks=["club_house", "rail_pass"],
    )
    assert neg_done["stage"] == "completed"
    signed = db.query_one("SELECT contract_expiry, contract_perks_json, goal_bonus FROM players WHERE id = ?", (target["id"],))
    assert signed["contract_expiry"] == "1913-06-30"
    assert "club_house" in signed["contract_perks_json"] and signed["goal_bonus"] == 500

    # 5. Squad-Building AI living transfer activity
    deals = run_ai_club_transfer_activity(db, ars["id"], "1908-07-25")
    assert isinstance(deals, list)

    # 6. Detailed Injury Rehabilitation progression (acute -> rehab -> match_sharpness)
    db.execute(
        "UPDATE players SET injury_days = 10, injury_total_days = 10, injury_type = 'Hamstring Strain', injury_severity = 'moderate', rehab_phase = 'acute', sharpness = 55 WHERE id = ?",
        (st["id"],),
    )
    advance_world(db, max_days=6)
    mid_inj = db.query_one("SELECT injury_days, rehab_phase FROM players WHERE id = ?", (st["id"],))
    assert mid_inj["injury_days"] < 10 and mid_inj["rehab_phase"] in ("rehab", "match_sharpness", "fit")

    # 7. Full Loan System (Loan IN + Option-to-Buy + Loan OUT + Recall)
    from backend.systems.loans import (
        accept_loan_out,
        exercise_loan_buy_option,
        offer_player_for_loan,
        recall_loaned_player,
        request_loan_in,
    )
    # Loan IN a U18 prospect from another club with optional buy fee
    loan_target = db.query_one(
        "SELECT * FROM players WHERE club_id != ? AND squad_status = 'u18' ORDER BY pa DESC LIMIT 1",
        (ars["id"],),
    )
    assert loan_target is not None
    opt_fee = int(loan_target["market_value"] * 1.3)
    lin = request_loan_in(db, ars["id"], loan_target["id"], loan_fee=50_000, wage_pct=100, option_to_buy=opt_fee)
    assert lin["accepted"] is True
    loaned_p = db.query_one("SELECT club_id, parent_club_id, loan_option_to_buy FROM players WHERE id = ?", (loan_target["id"],))
    assert loaned_p["club_id"] == ars["id"] and loaned_p["parent_club_id"] is not None
    # Exercise optional buy-out clause
    buy_res = exercise_loan_buy_option(db, ars["id"], loan_target["id"])
    assert buy_res["ok"] is True
    assert db.query_one("SELECT parent_club_id FROM players WHERE id = ?", (loan_target["id"],))["parent_club_id"] is None

    # Loan OUT a U18 player from ARS -> Accept AI loan offer -> Recall back!
    own_youth = db.query_one("SELECT * FROM players WHERE club_id = ? AND squad_status = 'u18' LIMIT 1", (ars["id"],))
    assert own_youth is not None
    lout = offer_player_for_loan(db, ars["id"], own_youth["id"], loan_fee=0, wage_pct=60)
    assert lout["ok"] is True and len(lout["offers"]) >= 1
    acc = accept_loan_out(db, ars["id"], own_youth["id"], lout["offers"][0]["club_id"], loan_fee=0, wage_pct=60)
    assert acc["ok"] is True
    assert db.query_one("SELECT parent_club_id FROM players WHERE id = ?", (own_youth["id"],))["parent_club_id"] == ars["id"]
    rec = recall_loaned_player(db, ars["id"], own_youth["id"])
    assert rec["ok"] is True
    assert db.query_one("SELECT club_id, parent_club_id FROM players WHERE id = ?", (own_youth["id"],))["club_id"] == ars["id"]
    db.close()


