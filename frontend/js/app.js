import { api, attrClass, attrLabel, esc, fmtMoney, packBadge, playerFullName, posClass, starRating, toast } from './api.js';
import { MatchPitch2D, renderShotMap, renderTacticsPitch } from './pitch2d.js';

const APP = {
  constants: null,
  loaded: false,
  state: null,
  saves: [],
  startTab: 'saves', // 'saves' | 'new' — cleanly separated!
  screen: 'inbox', // inbox | club | squad | academy | tactics | match | competitions | scouting | transfers | interviews | delegation | datahub
  lang: 'en',
  // Squad & Academy
  squadTab: 'senior',
  squadPlayers: [],
  squadFilter: { q: '', pos: '' },
  squadSort: { col: 'ca', dir: 'desc' },
  // Club Profile
  viewClubId: null,
  clubProfile: null,
  clubSquadTab: 'senior',
  // Inbox
  inboxMsgs: [],
  selectedMsgId: null,
  // Tactics (Default Club Tactic) + Temporary Pre-Match Lineup
  tacticsData: null,
  tempMatchTactic: null,
  // Competitions
  competitions: [],
  selectedCompId: null,
  compDetail: null,
  compSort: { col: 'points', dir: 'desc' },
  // Scouting
  scoutingResults: [],
  scoutAssignments: [],
  scoutingFilters: { q: '', pos: '', pack: '', status: '', min_age: '', max_age: '', min_ca: '', max_value: '', sort_by: 'ca', sort_dir: 'desc' },
  // Negotiations
  negotiations: [],
  activeNeg: null,
  // Interviews & Delegation
  interviews: [],
  delegation: null,
  // Data Hub
  dataHub: null,
  selectedRadarIdx: 0,
  // Live Match
  matchSnap: null,
  matchPitch: null,
  matchPlaying: false,
  matchSpeed: 1,
  matchTimer: null,
  // New Game Wizard (1908 Default)
  wizard: {
    save_name: 'The Football 1908',
    manager_name: 'Alex Manager',
    nation: 'ENG',
    tier: 1,
    club_short: 'MNU',
    name_mode: 'historical',
    language: 'en',
    anime_pack_enabled: true,
    anime_sources: ['blue_lock', 'ao_ashi', 'captain_tsubasa'],
    creating: false,
  },
};

function t(key) {
  const dict = APP.constants?.translations?.[APP.lang] || APP.constants?.translations?.en || {};
  return dict[key] || key;
}

async function boot() {
  try {
    const [consts, stateRes] = await Promise.all([api('/api/meta/constants'), api('/api/game/state')]);
    APP.constants = consts;
    APP.loaded = stateRes.loaded;
    APP.saves = stateRes.saves || [];
    APP.startTab = APP.saves.length > 0 ? 'saves' : 'new';
    if (stateRes.loaded) {
      APP.state = stateRes.state;
      APP.lang = APP.state.language || 'en';
      APP.viewClubId = APP.state.club.id;
      await loadScreenData('inbox');
    }
    render();
  } catch (err) {
    document.getElementById('app').innerHTML = `<div class="boot-screen"><div class="boot-logo">ERROR</div><div class="boot-sub">${esc(err.message)}</div></div>`;
  }
}

async function refreshState() {
  const res = await api('/api/game/state');
  APP.loaded = res.loaded;
  APP.state = res.state;
  APP.saves = res.saves || [];
  if (APP.state?.language) APP.lang = APP.state.language;
}

async function navigate(screen, opts = {}) {
  if (APP.matchTimer && screen !== 'match') stopMatchPlayback();
  APP.screen = screen;
  if (opts.squadTab) APP.squadTab = opts.squadTab;
  if (opts.clubId) APP.viewClubId = opts.clubId;
  await loadScreenData(screen);
  render();
}

async function openClubPage(clubId) {
  APP.viewClubId = Number(clubId);
  APP.clubSquadTab = 'senior';
  await navigate('club', { clubId: Number(clubId) });
}

async function loadScreenData(screen) {
  if (!APP.loaded || !APP.state) return;
  const cid = APP.state.club.id;
  if (screen === 'inbox') {
    const res = await api('/api/inbox');
    APP.inboxMsgs = res.messages;
    if (!APP.selectedMsgId && APP.inboxMsgs.length) APP.selectedMsgId = APP.inboxMsgs[0].id;
  } else if (screen === 'club') {
    APP.clubProfile = await api(`/api/club/${APP.viewClubId || cid}/profile`);
  } else if (screen === 'squad' || screen === 'academy') {
    const status = screen === 'academy' ? (APP.squadTab === 'u18' ? 'u18' : 'u15') : APP.squadTab;
    APP.squadPlayers = (await api(`/api/club/${cid}/squad?status=${status}`)).players;
  } else if (screen === 'tactics') {
    APP.tacticsData = await api('/api/tactics');
  } else if (screen === 'match') {
    if (!APP.matchSnap && APP.state.is_matchday) {
      APP.tacticsData = await api('/api/tactics');
      if (!APP.tempMatchTactic) {
        APP.tempMatchTactic = JSON.parse(JSON.stringify(APP.tacticsData.tactic));
      }
    }
  } else if (screen === 'competitions') {
    APP.competitions = (await api('/api/competitions')).competitions;
    if (!APP.selectedCompId) APP.selectedCompId = APP.state.club.league_id;
    APP.compDetail = await api(`/api/competitions/${APP.selectedCompId}/table`);
  } else if (screen === 'scouting') {
    const [, assignRes] = await Promise.all([runScoutingSearch(), api('/api/scouting/assignments')]);
    APP.scoutAssignments = assignRes.assignments || [];
  } else if (screen === 'transfers') {
    APP.negotiations = (await api('/api/negotiations')).negotiations || [];
    if (APP.activeNeg) APP.activeNeg = APP.negotiations.find((n) => n.id === APP.activeNeg.id) || APP.negotiations[0] || null;
    else if (APP.negotiations.length) APP.activeNeg = APP.negotiations[0];
  } else if (screen === 'interviews') {
    APP.interviews = (await api('/api/interviews')).interviews || [];
  } else if (screen === 'delegation') {
    APP.delegation = (await api('/api/delegation')).delegation;
  } else if (screen === 'datahub') {
    APP.dataHub = await api('/api/data-hub');
  }
}

async function runScoutingSearch() {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(APP.scoutingFilters)) {
    if (v !== '' && v != null) params.set(k, v);
  }
  APP.scoutingResults = (await api(`/api/scouting/search?${params.toString()}`)).players;
}

function sortArrow(activeCol, activeDir, col) {
  if (activeCol !== col) return '<span class="text-muted">⇅</span>';
  return activeDir === 'asc' ? '<span class="text-cyan">▲</span>' : '<span class="text-green">▼</span>';
}

// ============================================================
// ROOT SHELL
// ============================================================
function render() {
  const root = document.getElementById('app');
  if (!APP.loaded) {
    root.innerHTML = renderStartScreen();
    bindStartEvents();
    return;
  }

  const s = APP.state;
  const c = s.club;
  const isMD = s.is_matchday;
  const deleg = s.delegation || {};

  root.innerHTML = `
    <div class="shell">
      <header class="topbar">
        <div class="brand-area" style="cursor:pointer" data-open-club="${c.id}">
          <div class="club-crest" style="background:${c.primary_color};color:${c.primary_color.toLowerCase()==='#ffffff'?'#111':'#fff'}">${esc(c.short_name)}</div>
          <div>
            <div class="club-title">${esc(c.name)} <span class="badge green">THE FOOTBALL • ${s.season_year}</span></div>
            <div class="club-meta">${esc(s.manager_name)} • ${esc(c.city)}, ${esc(c.nation_name)} • ${esc(c.league_name)} (#${s.league_pos}, ${s.league_points} pts)</div>
          </div>
        </div>
        <div class="topbar-stats">
          <div class="lang-toggle" title="UI Language (Football terms stay English)">
            <button class="lang-btn ${APP.lang==='en'?'active':''}" data-set-lang="en">EN</button>
            <button class="lang-btn ${APP.lang==='vi'?'active':''}" data-set-lang="vi">VI</button>
            <button class="lang-btn ${APP.lang==='fr'?'active':''}" data-set-lang="fr">FR</button>
          </div>
          <div class="lang-toggle" title="${esc(t('lbl_name_mode'))}">
            <button class="lang-btn ${s.name_mode==='historical'?'active':''}" data-set-namemode="historical">1908</button>
            <button class="lang-btn ${s.name_mode==='procedural'?'active':''}" data-set-namemode="procedural">Gen</button>
          </div>
          <div class="stat-pill"><span class="lbl">${esc(t('lbl_date'))}</span><span class="val">${esc(s.current_date)}</span></div>
          <div class="stat-pill"><span class="lbl">${esc(t('lbl_budget'))}</span><span class="val text-green">${fmtMoney(c.transfer_budget)}</span></div>
          <div class="stat-pill"><span class="lbl">${esc(t('lbl_union'))}</span><span class="val ${s.union_tension>=65?'text-amber':'text-cyan'}">${s.union_tension}%</span></div>
          <button id="btn-continue" class="continue-btn ${isMD ? 'matchday' : ''}">
            ${isMD ? t('btn_matchday') : t('btn_continue')}
          </button>
        </div>
      </header>

      <aside class="sidebar">
        <div class="nav-section">${esc(t('nav_management'))}</div>
        ${navItem('inbox', t('nav_inbox'), s.unread_inbox > 0 ? `<span class="badge green">${s.unread_inbox}</span>` : '')}
        ${navItem('club', t('nav_club'), '')}
        ${navItem('squad', t('nav_squad'), `<span class="badge">${s.squad_counts.senior || 0}</span>`)}
        ${navItem('academy', t('nav_academy'), `<span class="badge cyan">${(s.squad_counts.u15 || 0) + (s.squad_counts.u18 || 0)}</span>`)}
        ${navItem('tactics', t('nav_tactics'), '')}
        ${navItem('delegation', t('nav_delegation'), deleg.preset && deleg.preset !== 'Full Control Manager' ? '<span class="badge cyan">AI</span>' : '')}

        <div class="nav-section">${esc(t('nav_match_section'))}</div>
        ${navItem('match', t('nav_match'), isMD ? '<span class="badge amber">LIVE</span>' : '')}
        ${navItem('datahub', t('nav_datahub'), '')}
        ${navItem('competitions', t('nav_competitions'), '')}

        <div class="nav-section">${esc(t('nav_recruitment'))}</div>
        ${navItem('scouting', t('nav_scouting'), s.active_scouts > 0 ? `<span class="badge amber">🚂${s.active_scouts}</span>` : '')}
        ${navItem('transfers', t('nav_transfers'), s.active_negotiations > 0 ? `<span class="badge green">${s.active_negotiations}</span>` : '')}
        ${navItem('interviews', t('nav_interviews'), s.pending_interviews > 0 ? `<span class="badge purple">${s.pending_interviews}</span>` : '')}

        <div style="margin-top:auto;padding-top:12px;border-top:1px solid var(--border);display:flex;flex-direction:column;gap:6px">
          <button id="btn-open-saves" class="btn" style="width:100%">📂 Load Save Game</button>
          <button id="btn-open-newgame" class="btn sm" style="width:100%">✨ New Career</button>
        </div>
      </aside>

      <main class="main" id="main-screen">
        ${s.striking_players > 0 ? `
          <div class="strike-banner">
            <div><strong style="color:#fca5a5">⚠ 1908 Players' Union Strike Active!</strong> ${s.striking_players} player(s) are refusing to play over the wage ceiling.</div>
            <div class="flex">
              <button class="btn sm primary" data-union-act="concede">Grant Wage Concession</button>
              <button class="btn sm danger" data-union-act="hold_firm">Stand Firm (Board +)</button>
            </div>
          </div>
        ` : ''}
        ${renderCurrentScreen()}
      </main>
    </div>
  `;

  bindShellEvents();
  bindScreenEvents();
}

function navItem(id, label, rightHtml) {
  return `<div class="nav-item ${APP.screen === id ? 'active' : ''}" data-nav="${id}"><span>${esc(label)}</span>${rightHtml}</div>`;
}

// ============================================================
// SEPARATED SAVE GAME & NEW GAME START HUB
// ============================================================
function renderStartScreen() {
  const w = APP.wizard;
  const clubs = APP.constants.club_catalog.filter((c) => c.nation === w.nation && c.tier === Number(w.tier));
  const nations = [
    { code: 'ENG', name: 'England (UK)' }, { code: 'ESP', name: 'Spain' },
    { code: 'ITA', name: 'Italy' }, { code: 'GER', name: 'Germany' }, { code: 'FRA', name: 'France' },
  ];

  return `
    <div class="start-screen">
      <div class="start-hero">
        <div class="flex-between mb-8">
          <div>
            <div class="start-title">THE <span>FOOTBALL</span> <span class="badge amber" style="font-size:13px;vertical-align:middle">1908 EDITION</span></div>
            <div class="start-sub">Utility-AI 2D Pitch • Fair Adaptive AI • 1–100 Scale • Role Fit Engine • Staff Delegation • 1908 Pioneers + Blue Lock / Ao Ashi / Captain Tsubasa</div>
          </div>
          <div class="lang-toggle">
            <button class="lang-btn ${w.language==='en'?'active':''}" data-wiz-lang="en">EN</button>
            <button class="lang-btn ${w.language==='vi'?'active':''}" data-wiz-lang="vi">VI</button>
            <button class="lang-btn ${w.language==='fr'?'active':''}" data-wiz-lang="fr">FR</button>
          </div>
        </div>

        <!-- Clean Separation: Save Games Screen vs New Game Wizard -->
        <div class="tabs" style="margin-bottom:16px">
          <button class="tab-btn ${APP.startTab==='saves'?'active':''}" data-start-tab="saves" style="padding:10px 22px;font-size:14px">
            📂 Saved Careers (${APP.saves.length})
          </button>
          <button class="tab-btn ${APP.startTab==='new'?'active':''}" data-start-tab="new" style="padding:10px 22px;font-size:14px">
            ✨ Start New 1908 Career
          </button>
        </div>

        ${APP.startTab === 'saves' ? `
          <div class="card">
            <div class="card-header">
              <div class="card-title">Load Saved Career (SQLite Save Manager)</div>
              <button class="btn primary sm" data-start-tab="new">+ Create New Career</button>
            </div>
            ${APP.saves.length === 0
              ? `<div style="padding:30px;text-align:center" class="text-muted">No saved careers found yet. Switch to <strong>Start New 1908 Career</strong> to begin!</div>`
              : `<div class="grid-3">
                  ${APP.saves.map((sv) => `
                    <div class="card" style="background:var(--bg-2);cursor:pointer" data-load-save="${esc(sv.filename)}">
                      <div class="flex-between mb-8">
                        <strong style="font-size:15px;color:#fff">${esc(sv.save_name)}</strong>
                        ${sv.anime_pack_enabled ? '<span class="badge purple">Anime</span>' : ''}
                      </div>
                      <div class="text-cyan" style="font-weight:700">${esc(sv.club_name)}</div>
                      <div class="text-dim" style="font-size:11px;margin-top:4px">Manager: ${esc(sv.manager_name)} • Date: ${esc(sv.current_date)}</div>
                      <div class="flex-between mt-12">
                        <span class="text-muted" style="font-size:11px">${sv.size_kb} KB</span>
                        <span class="btn primary sm">Load Career ▸</span>
                      </div>
                    </div>
                  `).join('')}
                </div>`
            }
          </div>
        ` : `
          <div class="card">
            <div class="card-header"><div class="card-title">New 1908 Career Setup</div><span class="badge cyan">192 Nickname Clubs • ~9,600 Players (14 U15 + 14 U18/Club)</span></div>
            <div class="grid-3 mb-8">
              <div><div class="text-dim mb-8" style="font-size:11px">Save Name</div><input id="wiz-save" style="width:100%" value="${esc(w.save_name)}" /></div>
              <div><div class="text-dim mb-8" style="font-size:11px">Manager Name</div><input id="wiz-mgr" style="width:100%" value="${esc(w.manager_name)}" /></div>
              <div>
                <div class="text-dim mb-8" style="font-size:11px">Player Names Mode (Switchable Anytime)</div>
                <select id="wiz-namemode" style="width:100%">
                  <option value="historical" ${w.name_mode==='historical'?'selected':''}>Historical 1908 Pioneers (Real Legends)</option>
                  <option value="procedural" ${w.name_mode==='procedural'?'selected':''}>Procedural Generated Names</option>
                </select>
              </div>
            </div>

            <div class="card mb-8" style="background:var(--bg-2);padding:10px 12px;">
              <div class="flex-between">
                <label class="flex" style="cursor:pointer;font-weight:700">
                  <input type="checkbox" id="wiz-anime" ${w.anime_pack_enabled ? 'checked' : ''} />
                  Include Season 1 Anime Pack (1–100 Scale + Unique Skills)
                </label>
                <span class="badge purple">Blue Lock • Ao Ashi • Captain Tsubasa</span>
              </div>
            </div>

            <div class="flex-between mb-8">
              <div class="tabs" style="margin:0">${nations.map((n) => `<button class="tab-btn ${w.nation === n.code ? 'active' : ''}" data-wiz-nation="${n.code}">${n.name}</button>`).join('')}</div>
              <div class="tabs" style="margin:0">
                <button class="tab-btn ${w.tier === 1 ? 'active' : ''}" data-wiz-tier="1">Tier 1</button>
                <button class="tab-btn ${w.tier === 2 ? 'active' : ''}" data-wiz-tier="2">Tier 2</button>
              </div>
            </div>

            <div class="club-picker-grid">
              ${clubs.map((c) => `
                <div class="club-card ${w.club_short === c.short_name ? 'selected' : ''}" data-wiz-club="${esc(c.short_name)}">
                  <div class="club-crest" style="background:${c.primary_color};color:${c.primary_color.toLowerCase()==='#ffffff'?'#111':'#fff'}">${esc(c.short_name)}</div>
                  <div style="min-width:0">
                    <div style="font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.name)}</div>
                    <div class="text-muted" style="font-size:11px">${esc(c.city)} • Est. ${c.founded} • Rep ${c.reputation}</div>
                  </div>
                </div>
              `).join('')}
            </div>

            <div class="flex-between mt-12">
              <div class="text-dim">Selected Club: <strong class="text-green">${esc(w.club_short)}</strong> • Start: <strong>1908-07-15</strong></div>
              <button id="btn-create-game" class="continue-btn" ${w.creating ? 'disabled' : ''}>
                ${w.creating ? 'Generating 1908 World (~9,600 Players)...' : 'CREATE & START CAREER ▸'}
              </button>
            </div>
          </div>
        `}
      </div>
    </div>
  `;
}

function bindStartEvents() {
  document.querySelectorAll('[data-start-tab]').forEach((b) => b.addEventListener('click', () => { APP.startTab = b.dataset.startTab; render(); }));
  document.querySelectorAll('[data-wiz-lang]').forEach((b) => b.addEventListener('click', () => { APP.wizard.language = b.dataset.wizLang; APP.lang = b.dataset.wizLang; render(); }));
  document.querySelectorAll('[data-load-save]').forEach((el) => el.addEventListener('click', async () => {
    try {
      const res = await api('/api/game/load', { method: 'POST', body: JSON.stringify({ filename: el.dataset.loadSave }) });
      APP.loaded = true; APP.state = res.state; APP.lang = res.state.language || 'en';
      APP.viewClubId = res.state.club.id; APP.screen = 'inbox'; APP.tempMatchTactic = null;
      await loadScreenData('inbox'); render(); toast(`Loaded ${res.state.save_name}`);
    } catch (e) { toast(e.message, true); }
  }));
  document.getElementById('wiz-save')?.addEventListener('input', (e) => { APP.wizard.save_name = e.target.value; });
  document.getElementById('wiz-mgr')?.addEventListener('input', (e) => { APP.wizard.manager_name = e.target.value; });
  document.getElementById('wiz-namemode')?.addEventListener('change', (e) => { APP.wizard.name_mode = e.target.value; });
  document.getElementById('wiz-anime')?.addEventListener('change', (e) => { APP.wizard.anime_pack_enabled = e.target.checked; });
  document.querySelectorAll('[data-wiz-nation]').forEach((b) => b.addEventListener('click', () => {
    APP.wizard.nation = b.dataset.wizNation;
    const first = APP.constants.club_catalog.find((c) => c.nation === APP.wizard.nation && c.tier === APP.wizard.tier);
    if (first) APP.wizard.club_short = first.short_name;
    render();
  }));
  document.querySelectorAll('[data-wiz-tier]').forEach((b) => b.addEventListener('click', () => {
    APP.wizard.tier = Number(b.dataset.wizTier);
    const first = APP.constants.club_catalog.find((c) => c.nation === APP.wizard.nation && c.tier === APP.wizard.tier);
    if (first) APP.wizard.club_short = first.short_name;
    render();
  }));
  document.querySelectorAll('[data-wiz-club]').forEach((el) => el.addEventListener('click', () => { APP.wizard.club_short = el.dataset.wizClub; render(); }));
  document.getElementById('btn-create-game')?.addEventListener('click', async () => {
    APP.wizard.creating = true; render();
    try {
      const res = await api('/api/game/new', {
        method: 'POST',
        body: JSON.stringify({
          save_name: APP.wizard.save_name, manager_name: APP.wizard.manager_name, club_short: APP.wizard.club_short,
          name_mode: APP.wizard.name_mode, language: APP.wizard.language, season_year: 1908,
          anime_pack_enabled: APP.wizard.anime_pack_enabled, anime_sources: APP.wizard.anime_sources,
        }),
      });
      APP.loaded = true; APP.state = res.state; APP.lang = res.state.language || 'en';
      APP.viewClubId = res.state.club.id; APP.wizard.creating = false; APP.screen = 'inbox'; APP.tempMatchTactic = null;
      await loadScreenData('inbox'); render();
      toast(`1908 World created: ${res.generated.clubs} clubs, ${res.generated.players.toLocaleString()} players!`);
    } catch (e) { APP.wizard.creating = false; render(); toast(e.message, true); }
  });
}

// ============================================================
// SCREEN ROUTER
// ============================================================
function renderCurrentScreen() {
  switch (APP.screen) {
    case 'inbox': return renderInboxScreen();
    case 'club': return renderClubProfileScreen();
    case 'squad': return renderSquadScreen(false);
    case 'academy': return renderSquadScreen(true);
    case 'tactics': return renderTacticsScreen();
    case 'delegation': return renderDelegationScreen();
    case 'match': return renderMatchScreen();
    case 'competitions': return renderCompetitionsScreen();
    case 'scouting': return renderScoutingScreen();
    case 'transfers': return renderTransfersScreen();
    case 'interviews': return renderInterviewsScreen();
    case 'datahub': return renderDataHubScreen();
    default: return '';
  }
}

// 1. INBOX
function renderInboxScreen() {
  const s = APP.state, c = s.club, nf = s.next_fixture;
  const ctx = s.manager_context || {};
  const activeMsg = APP.inboxMsgs.find((m) => m.id === APP.selectedMsgId) || APP.inboxMsgs[0];

  return `
    <div class="grid-3 mb-8">
      <div class="card">
        <div class="text-muted" style="font-size:11px;text-transform:uppercase">${esc(t('lbl_next_fixture'))}</div>
        ${nf ? `
          <div style="font-size:14px;font-weight:800;margin-top:4px">
            <span class="club-link" data-open-club="${nf.home_club_id}">${esc(nf.home_name)}</span> vs <span class="club-link" data-open-club="${nf.away_club_id}">${esc(nf.away_name)}</span>
          </div>
          <div class="text-dim" style="font-size:11px">${esc(nf.comp_name)} • ${esc(nf.round_name)} • ${esc(nf.match_date)}</div>
          <div class="flex mt-8">
            <button class="btn primary sm" id="btn-go-match">Prepare Matchday Squad</button>
            ${s.is_matchday ? `<button class="btn amber sm" id="btn-quick-ir">Instant Result</button>` : ''}
          </div>
        ` : '<div class="text-muted mt-8">Season break / No upcoming match.</div>'}
      </div>

      <div class="card">
        <div class="text-muted" style="font-size:11px;text-transform:uppercase">${esc(t('lbl_board_finances'))}</div>
        <div style="font-size:13px;font-weight:700;margin-top:4px">Target: ${esc(c.board_expectation)} (${c.board_confidence}%)</div>
        <div class="text-dim" style="font-size:11px">Balance: <strong class="text-green">${fmtMoney(c.balance)}</strong> • Unbeaten: <strong>${ctx.unbeaten_streak || 0}</strong></div>
        <div class="bar mt-8"><div class="bar-fill" style="width:${c.board_confidence}%"></div></div>
      </div>

      <div class="card">
        <div class="text-muted" style="font-size:11px;text-transform:uppercase">${esc(t('lbl_team_talk'))}</div>
        <div class="flex mt-8" style="flex-wrap:wrap">
          <button class="btn sm primary" data-team-talk="passionate">Passionate</button>
          <button class="btn sm" data-team-talk="assertive">Assertive</button>
          <button class="btn sm" data-team-talk="calm">Calm</button>
          <button class="btn sm" data-team-talk="praise">Praise</button>
          ${s.pending_interviews > 0 ? `<button class="btn sm" style="background:var(--purple);color:#fff" id="btn-open-press">🎙 Press (${s.pending_interviews})</button>` : ''}
        </div>
      </div>
    </div>

    <div class="grid-sidebar-split">
      <div class="card">
        <div class="card-header"><div class="card-title">Inbox (${APP.inboxMsgs.length})</div></div>
        <div class="inbox-list">
          ${APP.inboxMsgs.map((m) => `
            <div class="inbox-item ${m.is_read ? '' : 'unread'} ${activeMsg && activeMsg.id === m.id ? 'active' : ''}" data-msg-id="${m.id}">
              <div class="inbox-subj">${esc(m.subject)}</div>
              <div class="inbox-meta"><span>${esc(m.sender)}</span><span>${esc(m.msg_date)}</span></div>
            </div>
          `).join('')}
        </div>
      </div>
      <div class="card">
        ${activeMsg ? `
          <div class="card-header">
            <div><div class="card-title">${esc(activeMsg.subject)}</div><div class="text-muted" style="font-size:11px">From: ${esc(activeMsg.sender)} • ${esc(activeMsg.msg_date)}</div></div>
            <span class="badge cyan">${esc(activeMsg.category.toUpperCase())}</span>
          </div>
          <div style="white-space:pre-line;font-size:13px;line-height:1.65;color:#e2e8f0">${esc(activeMsg.body)}</div>
        ` : '<div class="text-muted">Select an inbox message to read.</div>'}
      </div>
    </div>
  `;
}

// 2. CLUB HOME PAGE
function renderClubProfileScreen() {
  const cp = APP.clubProfile;
  if (!cp) return '<div class="card">Loading Club Profile...</div>';
  const c = cp.club, st = cp.standing;
  const filteredPlayers = cp.players.filter((p) => APP.clubSquadTab === 'all' || p.squad_status === APP.clubSquadTab);

  return `
    <div class="card mb-8">
      <div class="flex-between" style="flex-wrap:wrap">
        <div class="flex" style="gap:14px">
          <div class="club-crest" style="width:54px;height:54px;font-size:16px;background:${c.primary_color};color:${c.primary_color.toLowerCase()==='#ffffff'?'#111':'#fff'}">${esc(c.short_name)}</div>
          <div>
            <div style="font-size:22px;font-weight:900;color:#fff">${esc(c.name)} ${cp.is_user_club ? '<span class="badge green">YOUR CLUB</span>' : ''}</div>
            <div class="text-dim">${esc(c.city)}, ${esc(c.nation_name)} • Founded <strong>${c.founded_year}</strong> • Manager: <strong class="text-cyan">${esc(c.manager_name)}</strong></div>
            <div class="text-muted" style="font-size:12px">Stadium: ${esc(c.stadium_name)} (${c.stadium_capacity.toLocaleString()} cap) • Reputation: ${c.reputation}/200</div>
          </div>
        </div>
        <div class="flex" style="gap:16px">
          <div class="stat-pill"><span class="lbl">Standing</span><span class="val text-green">${st ? `#${st.pos} (${st.points} pts)` : '—'}</span></div>
          <div class="stat-pill"><span class="lbl">Balance</span><span class="val text-cyan">${fmtMoney(c.balance)}</span></div>
          <div class="stat-pill"><span class="lbl">Youth / Academy</span><span class="val text-amber">${c.youth_rating}/20 • ${c.academy_facilities}/20</span></div>
        </div>
      </div>
      <div class="mt-12" style="color:#cbd5e1;font-size:13px">${esc(c.history_text)}</div>
      <div class="flex mt-8" style="flex-wrap:wrap">
        <span class="text-muted" style="font-size:11px">Competitions:</span>
        ${cp.competitions.map((cm) => `<span class="badge cyan">${esc(cm.name)}</span>`).join('')}
        <span class="text-muted" style="font-size:11px;margin-left:10px">Honors:</span>
        ${(c.honors || []).map((h) => `<span class="badge amber">🏆 ${esc(h)}</span>`).join('')}
        ${(cp.season_titles || []).map((t2) => `<span class="badge green">🏆 ${t2.season_year} ${esc(t2.comp_name)}</span>`).join('')}
      </div>
    </div>

    <div class="grid-sidebar-split">
      <div class="card">
        <div class="card-header"><div class="card-title">Recent & Upcoming Fixtures</div></div>
        ${cp.recent_fixtures.map((f) => `
          <div class="attr-row">
            <span class="text-muted" style="font-size:11px">${esc(f.match_date)} (${esc(f.comp_short)})</span>
            <span><strong>${esc(f.home_short)}</strong> ${f.played ? `${f.home_goals}-${f.away_goals}` : 'vs'} <strong>${esc(f.away_short)}</strong></span>
          </div>
        `).join('')}
      </div>
      <div class="card">
        <div class="card-header">
          <div class="card-title">Club Squad (${filteredPlayers.length})</div>
          <div class="tabs" style="margin:0">
            <button class="tab-btn ${APP.clubSquadTab==='senior'?'active':''}" data-club-sq="senior">Senior</button>
            <button class="tab-btn ${APP.clubSquadTab==='u18'?'active':''}" data-club-sq="u18">U18</button>
            <button class="tab-btn ${APP.clubSquadTab==='u15'?'active':''}" data-club-sq="u15">U15</button>
            <button class="tab-btn ${APP.clubSquadTab==='all'?'active':''}" data-club-sq="all">All</button>
          </div>
        </div>
        <div class="table-wrap" style="max-height:420px">
          <table class="fm-table">
            <thead><tr><th>Pos</th><th>Name</th><th>Lvl</th><th>Age</th><th>Nat</th><th>CA</th><th>PA</th><th>Value</th><th>G/A</th></tr></thead>
            <tbody>
              ${filteredPlayers.map((p) => `
                <tr data-open-player="${p.id}">
                  <td><span class="pos-pill ${posClass(p.primary_position)}">${esc(p.primary_position)}</span></td>
                  <td><strong>${esc(playerFullName(p))}</strong>${packBadge(p.origin_pack)}</td>
                  <td><span class="badge">${p.squad_status.toUpperCase()}</span></td>
                  <td>${p.age}</td><td>${esc(p.nation_code)}</td>
                  <td>${p.is_scouted ? `<strong>${p.ca}</strong>` : `<span class="attr-masked">${esc(p.ca_display)}</span>`}</td>
                  <td>${p.is_scouted ? `<span class="text-cyan">${p.pa}</span>` : `<span class="attr-masked">?</span>`}</td>
                  <td class="text-green">${fmtMoney(p.market_value)}</td>
                  <td>${p.goals}/${p.assists}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// 3. SQUAD & U15/U18 ACADEMY (FORM + CHEMISTRY + INJURY REHAB + BI-DIRECTIONAL SORT)
function renderSquadScreen(isAcademyMode) {
  const c = APP.state.club;
  const activeTab = isAcademyMode ? (APP.squadTab === 'u18' ? 'u18' : 'u15') : APP.squadTab;
  const f = APP.squadFilter;
  let rows = [...APP.squadPlayers].filter((p) => {
    if (f.pos && p.primary_position !== f.pos) return false;
    if (f.q && !playerFullName(p).toLowerCase().includes(f.q.toLowerCase())) return false;
    return true;
  });
  const { col, dir } = APP.squadSort;
  const mult = dir === 'asc' ? 1 : -1;
  rows.sort((a, b) => {
    let va = col === 'name' ? playerFullName(a) : a[col];
    let vb = col === 'name' ? playerFullName(b) : b[col];
    return typeof va === 'string' ? va.localeCompare(vb) * mult : ((va || 0) - (vb || 0)) * mult;
  });

  const injuredList = rows.filter((p) => p.injury_days > 0 || p.rehab_phase === 'match_sharpness');

  return `
    ${injuredList.length ? `
      <div class="card mb-8" style="background:rgba(239,68,68,0.09);border-color:rgba(239,68,68,0.35)">
        <div class="card-title mb-8" style="font-size:12px;color:#fca5a5">🏥 Medical Clinic & Rehabilitation (${injuredList.length} Player(s))</div>
        <div class="flex" style="flex-wrap:wrap;gap:8px">
          ${injuredList.map((p) => `
            <span class="badge ${p.injury_days>0?'red':'amber'}" style="cursor:pointer" data-open-player="${p.id}">
              ${esc(playerFullName(p))}: ${p.injury_days>0 ? `${esc(p.injury_type)} (${p.injury_days}d • ${p.rehab_phase.toUpperCase()})` : `Rebuilding Sharpness (${p.sharpness}%)`}
            </span>
          `).join('')}
        </div>
      </div>
    ` : ''}

    <div class="card">
      <div class="card-header" style="flex-wrap:wrap;gap:8px">
        <div>
          <div class="card-title">${isAcademyMode ? 'Expanded U15 & U18 Academy Hub' : 'First Team Squad (Form, Chemistry & Rehab)'}</div>
          <div class="text-muted" style="font-size:11px">Academy: ${c.academy_facilities}/20 • Youth: ${c.youth_rating}/20 • Click headers to sort ▲/▼</div>
        </div>
        <div class="flex" style="flex-wrap:wrap">
          <input id="sq-q" placeholder="Filter name..." value="${esc(f.q)}" style="width:130px" />
          <select id="sq-pos"><option value="">All Pos</option>${APP.constants.positions.map((p) => `<option value="${p}" ${f.pos===p?'selected':''}>${p}</option>`).join('')}</select>
          <div class="tabs" style="margin:0">
            <button class="tab-btn ${activeTab === 'senior' ? 'active' : ''}" data-sq-tab="senior">Senior (${APP.state.squad_counts.senior || 0})</button>
            <button class="tab-btn ${activeTab === 'u18' ? 'active' : ''}" data-sq-tab="u18">U18 (${APP.state.squad_counts.u18 || 0})</button>
            <button class="tab-btn ${activeTab === 'u15' ? 'active' : ''}" data-sq-tab="u15">U15 (${APP.state.squad_counts.u15 || 0})</button>
            <button class="tab-btn ${activeTab === 'loaned_out' ? 'active' : ''}" data-sq-tab="loaned_out">Out on Loan (${APP.state.squad_counts.loaned_out || 0})</button>
            <button class="tab-btn ${activeTab === 'all' ? 'active' : ''}" data-sq-tab="all">All</button>
          </div>
        </div>
      </div>

      <div class="table-wrap">
        <table class="fm-table">
          <thead>
            <tr>
              <th class="sort-th" data-sq-sort="primary_position">Pos ${sortArrow(col, dir, 'primary_position')}</th>
              <th class="sort-th" data-sq-sort="name">Name ${sortArrow(col, dir, 'name')}</th>
              <th class="sort-th" data-sq-sort="age">Age ${sortArrow(col, dir, 'age')}</th>
              <th class="sort-th" data-sq-sort="ca">CA ${sortArrow(col, dir, 'ca')}</th>
              <th class="sort-th" data-sq-sort="pa">PA ${sortArrow(col, dir, 'pa')}</th>
              <th class="sort-th" data-sq-sort="form_score">Form ${sortArrow(col, dir, 'form_score')}</th>
              <th class="sort-th" data-sq-sort="team_chemistry">Chem ${sortArrow(col, dir, 'team_chemistry')}</th>
              <th class="sort-th" data-sq-sort="fitness">Fit/Med ${sortArrow(col, dir, 'fitness')}</th>
              <th class="sort-th" data-sq-sort="morale">Mor ${sortArrow(col, dir, 'morale')}</th>
              <th>Contract</th>
              <th>Training</th>
              <th class="sort-th" data-sq-sort="goals">G/A ${sortArrow(col, dir, 'goals')}</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            ${rows.map((p) => `
              <tr data-open-player="${p.id}">
                <td><span class="pos-pill ${posClass(p.primary_position)}">${esc(p.primary_position)}</span></td>
                <td>
                  <strong>${esc(playerFullName(p))}</strong>${packBadge(p.origin_pack)}
                  ${p.parent_club_id && activeTab !== 'loaned_out' ? `<span class="badge cyan" title="On loan from ${esc(p.parent_club_name||'')}">LOAN IN</span>` : ''}
                  ${activeTab === 'loaned_out' ? `<span class="badge purple">→ ${esc(p.loaned_to_club || 'Loan')} (until ${esc(p.loan_expiry)})</span>` : ''}
                  ${p.unique_skills?.length ? `<span class="badge amber">★</span>` : ''}
                  ${p.on_strike ? '<span class="badge red">STRIKE</span>' : ''}
                </td>
                <td>${p.age}</td>
                <td><strong>${p.ca}</strong></td>
                <td class="text-cyan"><strong>${p.pa}</strong></td>
                <td><span class="badge ${p.form_color || ''}">${esc(p.form_label || 'Steady')}</span></td>
                <td><span class="${p.team_chemistry>=75?'text-green':'text-amber'}">${p.team_chemistry}%</span></td>
                <td>${p.injury_days > 0 ? `<span class="badge red">🏥 ${p.injury_days}d</span>` : `<span class="${p.fitness>=85?'text-green':'text-amber'}">${p.fitness}%</span>`}</td>
                <td>${p.morale}%</td>
                <td class="text-dim" style="font-size:11px">${esc(p.contract_expiry.slice(0, 7))}</td>
                <td onclick="event.stopPropagation()">
                  <select class="train-sel" data-train-pid="${p.id}">${APP.constants.training_focuses.map((tf) => `<option value="${esc(tf)}" ${p.training_focus===tf?'selected':''}>${esc(tf)}</option>`).join('')}</select>
                </td>
                <td>${p.goals}/${p.assists}</td>
                <td onclick="event.stopPropagation()">
                  ${activeTab === 'loaned_out' ? `<button class="btn sm amber" data-recall-pid="${p.id}">↩ Recall</button>` : ''}
                  ${activeTab !== 'loaned_out' && p.squad_status === 'u15' ? `<button class="btn sm primary" data-move-pid="${p.id}" data-move-to="u18">↑U18</button> <button class="btn sm amber" data-move-pid="${p.id}" data-move-to="senior">↑1st</button>` : ''}
                  ${activeTab !== 'loaned_out' && p.squad_status === 'u18' ? `<button class="btn sm primary" data-move-pid="${p.id}" data-move-to="senior">↑1st</button>` : ''}
                  ${activeTab !== 'loaned_out' && p.squad_status === 'senior' && p.age <= 18 ? `<button class="btn sm" data-move-pid="${p.id}" data-move-to="u18">↓U18</button>` : ''}
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

// 4. TACTICS SCREEN — ROLE & POSITION FIT RANKING (NOT RAW CA!) + BENCH PICKER
function renderTacticsScreen() {
  const td = APP.tacticsData;
  if (!td) return '<div class="card">Loading tactics...</div>';
  const tac = td.tactic;
  const playersById = new Map(td.players.map((p) => [p.id, p]));
  const formations = Object.keys(APP.constants.formations);
  const presets = Object.keys(APP.constants.tactical_presets);
  const starterIds = new Set(tac.slots.map((s) => s.player_id));
  const benchPool = td.players.filter((p) => !starterIds.has(p.id) && p.injury_days === 0 && p.on_strike === 0);

  return `
    <div class="grid-tactics">
      <div class="card">
        <div class="card-header">
          <div class="card-title">Club Default Tactics (Saved Template)</div>
          <div class="flex">
            <button class="btn sm" id="btn-autopick">Auto-Pick by Role Fit</button>
            <button class="btn sm primary" id="btn-save-tactics">Save Default Tactics</button>
          </div>
        </div>
        <div class="grid-2 mb-8">
          <div><div class="text-muted" style="font-size:10px">FORMATION (${formations.length})</div><select id="tac-formation" style="width:100%;margin-top:3px">${formations.map((f) => `<option value="${esc(f)}" ${tac.formation===f?'selected':''}>${esc(f)}</option>`).join('')}</select></div>
          <div><div class="text-muted" style="font-size:10px">STYLE PRESET (${presets.length})</div><select id="tac-preset" style="width:100%;margin-top:3px">${presets.map((pr) => `<option value="${esc(pr)}" ${tac.preset===pr?'selected':''}>${esc(pr)}</option>`).join('')}</select></div>
        </div>
        <div class="text-dim mb-8" style="font-size:11px">${esc(APP.constants.tactical_presets[tac.preset]?.description || '')}</div>
        <canvas id="tactics-pitch" class="pitch-canvas" width="388" height="450"></canvas>
      </div>

      <div style="display:flex;flex-direction:column;gap:14px">
        <div class="card">
          <div class="card-header"><div class="card-title">Team Instructions</div></div>
          <div class="grid-3">
            <div><div class="text-muted" style="font-size:10px">MENTALITY</div><select id="tac-mentality" style="width:100%;margin-top:3px">${APP.constants.mentality_levels.map((m) => `<option value="${esc(m)}" ${tac.mentality===m?'selected':''}>${esc(m)}</option>`).join('')}</select></div>
            <div><div class="text-muted" style="font-size:10px">TEMPO (${tac.tempo}/5)</div><input type="range" min="1" max="5" id="tac-tempo" value="${tac.tempo}" style="width:100%" /></div>
            <div><div class="text-muted" style="font-size:10px">DIRECTNESS (${tac.passing_directness}/5)</div><input type="range" min="1" max="5" id="tac-pass" value="${tac.passing_directness}" style="width:100%" /></div>
            <div><div class="text-muted" style="font-size:10px">PRESSING (${tac.pressing_intensity}/5)</div><input type="range" min="1" max="5" id="tac-press" value="${tac.pressing_intensity}" style="width:100%" /></div>
            <div><div class="text-muted" style="font-size:10px">DEF LINE (${tac.defensive_line}/5)</div><input type="range" min="1" max="5" id="tac-dline" value="${tac.defensive_line}" style="width:100%" /></div>
            <div><div class="text-muted" style="font-size:10px">WIDTH (${tac.width}/5)</div><input type="range" min="1" max="5" id="tac-width" value="${tac.width}" style="width:100%" /></div>
          </div>
          <div class="flex mt-8" style="flex-wrap:wrap;gap:14px">
            <label class="flex"><input type="checkbox" id="tac-cp" ${tac.counter_press?'checked':''}/> Counter-Press</label>
            <label class="flex"><input type="checkbox" id="tac-ca" ${tac.counter_attack?'checked':''}/> Counter-Attack</label>
            <label class="flex"><input type="checkbox" id="tac-wbib" ${tac.work_ball_into_box?'checked':''}/> Work Ball Into Box</label>
            <label class="flex"><input type="checkbox" id="tac-pood" ${tac.play_out_of_defence?'checked':''}/> Play Out of Defence</label>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Starting XI — Sorted by Best Position & Role Fit %</div>
            <span class="badge green">Role Suitability Ranking</span>
          </div>
          <div class="table-wrap" style="max-height:290px">
            <table class="fm-table">
              <thead><tr><th>Pos</th><th>Best-Fit Player (Sorted by Role Suitability)</th><th>Role</th><th>Duty</th></tr></thead>
              <tbody>
                ${tac.slots.map((slot, idx) => {
                  const roleOpts = APP.constants.roles_by_position[slot.pos] || [{ role: 'Central Midfielder', duties: ['Support'] }];
                  const curRoleObj = roleOpts.find((r) => r.role === slot.role) || roleOpts[0];
                  const ranked = (td.slot_rankings && td.slot_rankings[idx]) || td.players.map((p) => ({ player_id: p.id, fit_score: 70, pos_label: p.primary_position }));
                  return `
                    <tr>
                      <td><span class="pos-pill ${posClass(slot.pos)}">${esc(slot.pos)}</span></td>
                      <td>
                        <select class="slot-player" data-slot="${idx}" style="width:100%">
                          ${ranked.map((r) => {
                            const p = playersById.get(r.player_id);
                            if (!p) return '';
                            return `<option value="${p.id}" ${slot.player_id===p.id?'selected':''}>[${r.fit_score}% Fit • ${r.pos_label}] ${esc(playerFullName(p))} (${p.primary_position}, CA ${p.ca}/PA ${p.pa}, Fit ${p.fitness}%, ${p.form_label}${p.injury_days>0?' 🏥':''})</option>`;
                          }).join('')}
                        </select>
                      </td>
                      <td><select class="slot-role" data-slot="${idx}" style="width:100%">${roleOpts.map((r) => `<option value="${esc(r.role)}" ${slot.role===r.role?'selected':''}>${esc(r.role)}</option>`).join('')}</select></td>
                      <td><select class="slot-duty" data-slot="${idx}">${curRoleObj.duties.map((d) => `<option value="${esc(d)}" ${slot.duty===d?'selected':''}>${esc(d)}</option>`).join('')}</select></td>
                    </tr>
                  `;
                }).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Substitutes Bench (${(tac.bench_ids || []).length}/7 Selected)</div></div>
          <div class="flex" style="flex-wrap:wrap;gap:6px">
            ${benchPool.slice(0, 18).map((p) => {
              const onBench = (tac.bench_ids || []).includes(p.id);
              return `<button class="btn sm ${onBench?'primary':''}" data-toggle-bench="${p.id}">${onBench?'✓ ':''}${esc(playerFullName(p))} (${p.primary_position}, CA ${p.ca}/PA ${p.pa}, ${p.fitness}%)</button>`;
            }).join('')}
          </div>
        </div>
      </div>
    </div>
  `;
}

// 5. STAFF & DELEGATION SCREEN (FLEXIBLE DIRECTOR OF FOOTBALL / PURE COACH MODES)
function renderDelegationScreen() {
  const d = APP.delegation || APP.state.delegation || {};
  const tasks = [
    { key: 'training', label: 'Weekly Training Focus', desc: 'AI Assistant automatically optimizes individual Training Focus for every Senior, U18, and U15 player.' },
    { key: 'youth_contracts', label: 'U15 / U18 Youth Contracts', desc: 'Head of Youth Development automatically renews promising academy contracts before expiry.' },
    { key: 'press_conferences', label: 'Press Conferences & Media', desc: 'Assistant Manager answers routine press interviews diplomatically and sends summaries to Inbox.' },
    { key: 'scouting', label: '1908 Rail Scouting Dispatch', desc: 'Chief Scout automatically sends scouts by train to inspect high-potential wonderkids.' },
    { key: 'matchday_tactics', label: 'Matchday Lineup & Auto-Play (Director of Football)', desc: 'When set to AI Staff, your Assistant manages matchdays automatically so you can focus purely on transfers, finances & squad building!' },
  ];

  return `
    <div class="card mb-8">
      <div class="card-header">
        <div>
          <div class="card-title">Flexible Staff Delegation & Role Mode</div>
          <div class="text-muted" style="font-size:11px">Choose how much micro-management you want — switch anytime between Full Manager, Pure Tactical Coach, or Director of Football!</div>
        </div>
        <span class="badge cyan">Active Mode: ${esc(d.preset || 'Full Control Manager')}</span>
      </div>
      <div class="grid-3">
        ${Object.keys(APP.constants.delegation_presets).map((pname) => `
          <div class="card" style="background:var(--bg-2);border-color:${d.preset===pname?'var(--accent)':'var(--border)'};cursor:pointer" data-deleg-preset="${esc(pname)}">
            <div style="font-weight:800;font-size:14px;color:#fff">${esc(pname)}</div>
            <div class="text-dim mt-8" style="font-size:11px">
              ${pname === 'Full Control Manager' ? 'You handle every match, training session, interview, scout trip, and transfer.' : (pname === 'Pure Tactical Coach' ? 'Focus purely on Tactics & 2D Matchdays — AI Staff handle training, youth contracts, press & scouting.' : 'Play as Director of Football — you control transfers, contracts, academy & finances while AI Staff run matches!')}
            </div>
          </div>
        `).join('')}
      </div>
    </div>

    <div class="card">
      <div class="card-header"><div class="card-title">Per-Task Delegation Controls</div></div>
      ${tasks.map((tk) => `
        <div class="flex-between" style="padding:10px 0;border-bottom:1px solid var(--border)">
          <div>
            <div style="font-weight:700;font-size:13px">${esc(tk.label)}</div>
            <div class="text-muted" style="font-size:11px">${esc(tk.desc)}</div>
          </div>
          <div class="flex">
            <button class="btn sm ${d[tk.key]!=='assistant'?'primary':''}" data-deleg-key="${tk.key}" data-deleg-val="user">You Control</button>
            <button class="btn sm ${d[tk.key]==='assistant'?'amber':''}" data-deleg-key="${tk.key}" data-deleg-val="assistant">Delegate to AI Staff</button>
          </div>
        </div>
      `).join('')}
    </div>
  `;
}

// 6. 2D MATCH CENTRE (TEMPORARY PRE-MATCH LINEUP + FREE IN-MATCH SUBS & POSITION SWAPS!)
function renderMatchScreen() {
  const s = APP.state, nf = s.next_fixture, m = APP.matchSnap;

  if (!m) {
    if (!nf || !s.is_matchday) {
      return `
        <div class="card" style="max-width:680px;margin:30px auto;text-align:center;padding:28px">
          <div class="card-title" style="font-size:18px;margin-bottom:8px">2D Match Centre</div>
          ${nf ? `<div style="font-size:18px;font-weight:800;margin:12px 0">${esc(nf.home_name)} vs ${esc(nf.away_name)}</div><div class="text-amber">Scheduled for ${esc(nf.match_date)} (Today: ${esc(s.current_date)}). Press <strong>CONTINUE</strong> to reach Match Day!</div>` : '<div class="text-muted">No upcoming match.</div>'}
        </div>
      `;
    }
    // TEMPORARY PRE-MATCH SELECTION SCREEN (does NOT overwrite clubs.tactic_json!)
    const tt = APP.tempMatchTactic || APP.tacticsData?.tactic;
    const players = APP.tacticsData?.players || [];
    const playersById = new Map(players.map((p) => [p.id, p]));
    const starterIds = new Set((tt?.slots || []).map((sl) => sl.player_id));
    const benchPool = players.filter((p) => !starterIds.has(p.id) && p.injury_days === 0 && p.on_strike === 0);

    return `
      <div class="card mb-8">
        <div class="flex-between" style="flex-wrap:wrap;gap:10px">
          <div>
            <div style="font-size:20px;font-weight:900">${esc(nf.home_name)} vs ${esc(nf.away_name)} <span class="badge amber">TEMPORARY MATCHDAY LINEUP</span></div>
            <div class="text-dim" style="font-size:12px">${esc(nf.comp_name)} • ${esc(nf.round_name)} • Changes here apply ONLY to today's match (your club's saved Default Tactics stay intact!).</div>
          </div>
          <div class="flex">
            <button class="continue-btn" id="btn-kickoff-2d">▶ KICK OFF (LIVE 2D)</button>
            <button class="btn amber" id="btn-instant-result" style="padding:10px 16px">⚡ INSTANT RESULT</button>
          </div>
        </div>
      </div>

      ${tt ? `
        <div class="grid-2">
          <div class="card">
            <div class="card-header"><div class="card-title">Matchday Starting XI (Sorted by Role Fit %)</div><button class="btn sm" id="btn-temp-reset">Reset to Default</button></div>
            <div class="table-wrap" style="max-height:380px">
              <table class="fm-table">
                <thead><tr><th>Pos</th><th>Player (Best Fit First)</th><th>Role</th></tr></thead>
                <tbody>
                  ${tt.slots.map((sl, idx) => {
                    const ranked = (APP.tacticsData?.slot_rankings?.[idx]) || players.map((p) => ({ player_id: p.id, fit_score: 70, pos_label: p.primary_position }));
                    return `
                      <tr>
                        <td><span class="pos-pill ${posClass(sl.pos)}">${esc(sl.pos)}</span></td>
                        <td>
                          <select class="temp-slot-player" data-tslot="${idx}" style="width:100%">
                            ${ranked.map((r) => {
                              const p = playersById.get(r.player_id);
                              if (!p) return '';
                              return `<option value="${p.id}" ${sl.player_id===p.id?'selected':''}>[${r.fit_score}% Fit] ${esc(playerFullName(p))} (CA ${p.ca}/PA ${p.pa}, ${p.fitness}%, ${p.form_label}${p.injury_days>0?' 🏥':''})</option>`;
                            }).join('')}
                          </select>
                        </td>
                        <td class="text-dim" style="font-size:11px">${esc(sl.role)} (${sl.duty[0]})</td>
                      </tr>
                    `;
                  }).join('')}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Select Matchday Bench (${(tt.bench_ids || []).length}/7 Subs)</div></div>
            <div class="text-dim mb-8" style="font-size:11px">Click players below to toggle who sits on today's temporary 7-man bench:</div>
            <div class="flex" style="flex-wrap:wrap;gap:6px">
              ${benchPool.slice(0, 22).map((p) => {
                const onB = (tt.bench_ids || []).includes(p.id);
                return `<button class="btn sm ${onB?'primary':''}" data-temp-bench="${p.id}">${onB?'✓ ':''}${esc(playerFullName(p))} (${p.primary_position}, CA ${p.ca}/PA ${p.pa}, ${p.fitness}%)</button>`;
              }).join('')}
            </div>
          </div>
        </div>
      ` : ''}
    `;
  }

  // LIVE 2D MATCH VIEWER WITH FREE BENCH SUBS (ROLE/DUTY) & ON-PITCH POSITION SWAPS!
  const userSide = m.home.id === s.club.id ? 'home' : 'away';
  const myTeam = m[userSide];
  const activeLineup = myTeam.lineup.filter((p) => !p.sent_off);

  return `
    <div class="scoreboard">
      <div class="sb-team">
        <div class="club-crest" style="background:${m.home.primary_color};color:${m.home.primary_color.toLowerCase()==='#ffffff'?'#111':'#fff'}">${esc(m.home.short_name)}</div>
        <span>${esc(m.home.name)}</span>
      </div>
      <div class="sb-center">
        <div class="text-muted" style="font-size:10px;text-transform:uppercase">${esc(m.competition)} • ${esc(m.round_name)}</div>
        <div class="sb-score">${m.home.goals} - ${m.away.goals}</div>
        <div class="sb-clock">${m.finished ? 'FULL TIME' : `${m.minute}'`}</div>
        ${m.weather ? `<div class="weather-pill">⛅ ${esc(m.weather.label)}</div>` : ''}
      </div>
      <div class="sb-team away">
        <span>${esc(m.away.name)}</span>
        <div class="club-crest" style="background:${m.away.primary_color};color:${m.away.primary_color.toLowerCase()==='#ffffff'?'#111':'#fff'}">${esc(m.away.short_name)}</div>
      </div>
    </div>

    <div class="grid-match">
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="card" style="padding:10px">
          <canvas id="match-canvas" class="pitch-canvas" width="820" height="480"></canvas>
          <div class="flex-between mt-8">
            <div class="flex">
              ${!m.finished ? `
                <button class="btn primary" id="btn-match-toggle">${APP.matchPlaying ? '❚❚ Pause' : '▶ Play'}</button>
                <button class="btn ${APP.matchSpeed===1?'primary':''} sm" data-spd="1">1x</button>
                <button class="btn ${APP.matchSpeed===2?'primary':''} sm" data-spd="2">2x</button>
                <button class="btn ${APP.matchSpeed===4?'primary':''} sm" data-spd="4">4x</button>
                <button class="btn amber sm" id="btn-match-ir">⚡ Instant Finish</button>
              ` : `<button class="continue-btn" id="btn-match-exit">✓ Finish & Return</button>`}
            </div>
            <div class="flex" style="font-size:12px">
              <span>xG: <strong class="text-cyan">${m.home.xg.toFixed(2)}</strong> - <strong class="text-cyan">${m.away.xg.toFixed(2)}</strong></span>
              <span>Shots: <strong>${m.home.shots}</strong>(${m.home.shots_on_target}) - <strong>${m.away.shots}</strong>(${m.away.shots_on_target})</span>
              <span>Poss: <strong>${m.home.possession}%</strong> - <strong>${m.away.possession}%</strong></span>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-header"><div class="card-title">Live Commentary & Adaptive AI Feed</div></div>
          <div class="commentary-box">
            ${[...m.commentary].reverse().map((cm) => `<div class="comm-line ${cm.type || ''}"><strong>${cm.minute}'</strong> ${esc(cm.text)}</div>`).join('')}
          </div>
        </div>
      </div>

      <div style="display:flex;flex-direction:column;gap:10px">
        <div class="card">
          <div class="card-header"><div class="card-title">Touchline Shouts & Live Tactics</div></div>
          <div class="flex mb-8" style="flex-wrap:wrap">
            ${APP.constants.touchline_shouts.map((sh) => `<button class="btn sm" data-shout="${sh.id}" ${m.finished?'disabled':''}>${esc(sh.label)}</button>`).join('')}
          </div>
          <div class="grid-2 mt-8">
            <select id="live-mentality" ${m.finished?'disabled':''}>${APP.constants.mentality_levels.map((mt) => `<option value="${esc(mt)}" ${myTeam.tactic.mentality===mt?'selected':''}>${esc(mt)}</option>`).join('')}</select>
            <select id="live-preset" ${m.finished?'disabled':''}>${Object.keys(APP.constants.tactical_presets).map((pr) => `<option value="${esc(pr)}" ${myTeam.tactic.preset===pr?'selected':''}>${esc(pr)}</option>`).join('')}</select>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Flexible Subs (${myTeam.subs_used}/5) & Pitch Swaps</div></div>
          <div class="grid-2 mb-8">
            <select id="sub-out" ${m.finished?'disabled':''}>${activeLineup.map((p) => `<option value="${p.id}">OUT: ${esc(p.name)} (${p.pos}, CA ${p.ca}/PA ${p.pa}, ${p.fitness}%)</option>`).join('')}</select>
            <select id="sub-in" ${m.finished?'disabled':''}>${myTeam.bench.map((b) => `<option value="${b.id}">IN: ${esc(b.name)} (${b.pos}, CA ${b.ca}/PA ${b.pa}, ${b.fitness}%)</option>`).join('')}</select>
          </div>
          <button class="btn primary sm mb-8" id="btn-make-sub" style="width:100%" ${m.finished || myTeam.subs_used >= 5 || !myTeam.bench.length ? 'disabled' : ''}>Bring On Substitute</button>

          <!-- Swap any two on-pitch players' positions live! -->
          <div class="text-muted" style="font-size:10px;text-transform:uppercase;margin-bottom:4px">Swap Any 2 On-Pitch Positions Live</div>
          <div class="grid-2 mb-8">
            <select id="swap-a" ${m.finished?'disabled':''}>${activeLineup.map((p) => `<option value="${p.id}">${esc(p.name)} (${p.pos}, CA ${p.ca}/PA ${p.pa})</option>`).join('')}</select>
            <select id="swap-b" ${m.finished?'disabled':''}>${[...activeLineup].reverse().map((p) => `<option value="${p.id}">${esc(p.name)} (${p.pos}, CA ${p.ca}/PA ${p.pa})</option>`).join('')}</select>
          </div>
          <button class="btn sm" id="btn-swap-pos" style="width:100%" ${m.finished?'disabled':''}>⇄ Swap Pitch Positions</button>

          <div class="table-wrap mt-8" style="max-height:210px">
            <table class="fm-table">
              <thead><tr><th>Pos</th><th>Player</th><th>CA/PA</th><th>Fit</th><th>Rtg</th></tr></thead>
              <tbody>
                ${myTeam.lineup.map((p) => `<tr style="${p.sent_off?'opacity:0.4':''}"><td>${esc(p.pos)}</td><td><strong>${esc(p.name)}</strong>${p.red?' 🟥':(p.yellow?' 🟨':'')}</td><td style="font-size:11px">${p.ca}/<span class="text-cyan">${p.pa}</span></td><td class="${p.fitness>=75?'text-green':'text-amber'}">${p.fitness}%</td><td><strong>${p.rating.toFixed(1)}</strong></td></tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  `;
}

// 7. COMPETITIONS
function renderCompetitionsScreen() {
  const cd = APP.compDetail, userCid = APP.state.club.id;
  const { col, dir } = APP.compSort;
  let tableRows = cd ? [...cd.table] : [];
  if (tableRows.length) {
    const mult = dir === 'asc' ? 1 : -1;
    tableRows.sort((a, b) => (typeof a[col] === 'string' ? a[col].localeCompare(b[col]) * mult : ((a[col] || 0) - (b[col] || 0)) * mult));
  }
  return `
    <div class="card mb-8" style="padding:10px 14px">
      <div class="flex-between" style="flex-wrap:wrap">
        <div class="card-title">European Competitions (Click Club Names for Club Profile)</div>
        <select id="comp-selector" style="min-width:290px">${APP.competitions.map((cp) => `<option value="${cp.id}" ${cp.id===APP.selectedCompId?'selected':''}>${esc(cp.name)} ${cp.nation_code ? '('+cp.nation_code+')' : '(UEFA)'}</option>`).join('')}</select>
      </div>
    </div>
    ${cd ? `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><div class="card-title">${esc(cd.competition.name)}</div></div>
          ${cd.competition.comp_type === 'league' ? `
            <div class="table-wrap">
              <table class="fm-table">
                <thead>
                  <tr>
                    <th class="sort-th" data-cp-sort="pos"># ${sortArrow(col, dir, 'pos')}</th>
                    <th class="sort-th" data-cp-sort="name">Club ${sortArrow(col, dir, 'name')}</th>
                    <th>P</th><th class="sort-th" data-cp-sort="won">W</th><th>D</th><th>L</th>
                    <th class="sort-th" data-cp-sort="gd">GD ${sortArrow(col, dir, 'gd')}</th>
                    <th class="sort-th" data-cp-sort="xgf">xGF ${sortArrow(col, dir, 'xgf')}</th>
                    <th class="sort-th" data-cp-sort="points">Pts ${sortArrow(col, dir, 'points')}</th>
                    <th>Form</th>
                  </tr>
                </thead>
                <tbody>
                  ${tableRows.map((r) => {
                    let zone = '';
                    if (cd.competition.tier === 1) { if (r.pos <= 4) zone = 'zone-ucl'; else if (r.pos <= 6) zone = 'zone-uel'; else if (r.pos > cd.table.length - 3) zone = 'zone-rel'; }
                    else if (r.pos <= 3) zone = 'zone-pro';
                    return `<tr class="${zone} ${r.club_id===userCid?'user-row':''}"><td>${r.pos}</td><td><span class="club-link" data-open-club="${r.club_id}">${esc(r.name)}</span></td><td>${r.played}</td><td>${r.won}</td><td>${r.drawn}</td><td>${r.lost}</td><td>${r.gd >= 0 ? '+'+r.gd : r.gd}</td><td class="text-cyan">${r.xgf.toFixed(1)}</td><td><strong>${r.points}</strong></td><td>${r.form.map((f) => `<span class="form-${f}">${f}</span>`).join('')}</td></tr>`;
                  }).join('')}
                </tbody>
              </table>
            </div>
          ` : `
            <div class="table-wrap"><table class="fm-table"><thead><tr><th>Date</th><th>Round</th><th>Home</th><th>Score</th><th>Away</th></tr></thead><tbody>
              ${cd.fixtures.map((f) => `<tr class="${(f.home_club_id===userCid||f.away_club_id===userCid)?'user-row':''}"><td>${esc(f.match_date)}</td><td>${esc(f.round_name)}</td><td><span class="club-link" data-open-club="${f.home_club_id}">${esc(f.home_name)}</span></td><td><strong>${f.played ? `${f.home_goals} - ${f.away_goals}` : 'vs'}</strong></td><td><span class="club-link" data-open-club="${f.away_club_id}">${esc(f.away_name)}</span></td></tr>`).join('')}
            </tbody></table></div>
          `}
        </div>
        <div class="card">
          <div class="card-header"><div class="card-title">Top Scorers & xG Leaders</div></div>
          <div class="table-wrap"><table class="fm-table"><thead><tr><th>Player</th><th>Club</th><th>Pos</th><th>Apps</th><th>Goals</th><th>Ast</th><th>xG</th></tr></thead><tbody>
            ${cd.top_scorers.length ? cd.top_scorers.map((p) => `<tr data-open-player="${p.id}"><td><strong>${esc(p.name)}</strong>${packBadge(p.origin_pack)}</td><td onclick="event.stopPropagation()"><span class="club-link" data-open-club="${p.club_id}">${esc(p.club_short)}</span></td><td><span class="pos-pill ${posClass(p.pos)}">${esc(p.pos)}</span></td><td>${p.apps}</td><td><strong class="text-green">${p.goals}</strong></td><td>${p.assists}</td><td class="text-cyan">${p.xg}</td></tr>`).join('') : '<tr><td colspan="7" class="text-muted">No matches played yet.</td></tr>'}
          </tbody></table></div>
        </div>
      </div>
    ` : ''}
  `;
}

// 8. SCOUTING
function renderScoutingScreen() {
  const f = APP.scoutingFilters;
  const inTransit = APP.scoutAssignments.filter((a) => a.status === 'in_transit');
  return `
    <div class="card mb-8">
      <div class="card-header">
        <div><div class="card-title">1908 Blind Scouting & Global Database (~9,600 Players)</div><div class="text-muted" style="font-size:11px">${esc(t('lbl_blind_warning'))}</div></div>
        <button class="btn sm" style="background:var(--purple);color:#fff" id="btn-open-csv">⬆ Import CSV</button>
      </div>
      ${inTransit.length ? `<div class="mb-8" style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.35);border-radius:6px;padding:7px 10px;font-size:12px"><strong class="text-amber">🚂 Scouts Travelling (${inTransit.length}):</strong> ${inTransit.map((a) => `<span class="badge amber">${esc(a.first_name)} ${esc(a.last_name)} (Due ${esc(a.arrival_date)})</span>`).join(' ')}</div>` : ''}
      <div class="flex" style="flex-wrap:wrap;gap:7px">
        <input id="sc-q" placeholder="Player or Club..." value="${esc(f.q)}" style="width:170px" />
        <select id="sc-pos"><option value="">All Pos</option>${APP.constants.positions.map((p) => `<option value="${p}" ${f.pos===p?'selected':''}>${p}</option>`).join('')}</select>
        <select id="sc-pack">
          <option value="">All Packs</option>
          <option value="pioneers_1908" ${f.pack==='pioneers_1908'?'selected':''}>1908 Pioneers</option>
          <option value="anime" ${f.pack==='anime'?'selected':''}>All Anime (Season 1)</option>
          <option value="blue_lock" ${f.pack==='blue_lock'?'selected':''}>Blue Lock</option>
          <option value="ao_ashi" ${f.pack==='ao_ashi'?'selected':''}>Ao Ashi</option>
          <option value="captain_tsubasa" ${f.pack==='captain_tsubasa'?'selected':''}>Captain Tsubasa</option>
          <option value="real_import" ${f.pack==='real_import'?'selected':''}>Imported CSV</option>
        </select>
        <select id="sc-status"><option value="">All Levels</option><option value="senior" ${f.status==='senior'?'selected':''}>Senior</option><option value="u18" ${f.status==='u18'?'selected':''}>U18</option><option value="u15" ${f.status==='u15'?'selected':''}>U15 Academy</option></select>
        <input id="sc-min-age" type="number" placeholder="Min Age" value="${esc(f.min_age)}" style="width:74px" />
        <input id="sc-max-age" type="number" placeholder="Max Age" value="${esc(f.max_age)}" style="width:74px" />
        <input id="sc-min-ca" type="number" placeholder="Min CA" value="${esc(f.min_ca)}" style="width:74px" />
        <button class="btn primary" id="btn-sc-go">Filter</button>
        <button class="btn sm" id="btn-sc-flip">Order: ${f.sort_dir==='desc'?'Top → Bot ▼':'Bot → Top ▲'}</button>
      </div>
    </div>
    <div class="card">
      <div class="table-wrap"><table class="fm-table"><thead><tr>
        <th class="sort-th" data-sc-sort="pos">Pos ${sortArrow(f.sort_by, f.sort_dir, 'pos')}</th>
        <th class="sort-th" data-sc-sort="name">Name ${sortArrow(f.sort_by, f.sort_dir, 'name')}</th>
        <th>Club</th><th>Lvl</th>
        <th class="sort-th" data-sc-sort="age">Age ${sortArrow(f.sort_by, f.sort_dir, 'age')}</th>
        <th>Nat</th>
        <th class="sort-th" data-sc-sort="ca">CA ${sortArrow(f.sort_by, f.sort_dir, 'ca')}</th>
        <th class="sort-th" data-sc-sort="pa">PA ${sortArrow(f.sort_by, f.sort_dir, 'pa')}</th>
        <th class="sort-th" data-sc-sort="value">Value ${sortArrow(f.sort_by, f.sort_dir, 'value')}</th>
        <th>Scout</th>
      </tr></thead><tbody>
        ${APP.scoutingResults.map((p) => `<tr data-open-player="${p.id}"><td><span class="pos-pill ${posClass(p.primary_position)}">${esc(p.primary_position)}</span></td><td><strong>${esc(playerFullName(p))}</strong>${packBadge(p.origin_pack)}</td><td onclick="event.stopPropagation()">${p.club_id ? `<span class="club-link" data-open-club="${p.club_id}">${esc(p.club_name)}</span>` : 'Free Agent'}</td><td><span class="badge">${p.squad_status.toUpperCase()}</span></td><td>${p.age}</td><td>${esc(p.nation_code)}</td><td>${p.is_scouted ? `<strong>${p.ca}</strong>` : `<span class="attr-masked">${esc(p.ca_display)}</span>`}</td><td>${p.is_scouted ? `<strong class="text-cyan">${p.pa}</strong>` : `<span class="attr-masked">?</span>`}</td><td class="text-green">${fmtMoney(p.market_value)}</td><td onclick="event.stopPropagation()">${p.is_scouted ? '<span class="badge green">✓</span>' : (p.in_transit ? '<span class="badge amber">🚂</span>' : `<button class="btn sm cyan" data-dispatch-scout="${p.id}">🚂 Dispatch</button>`)}</td></tr>`).join('')}
      </tbody></table></div>
    </div>
  `;
}

// 9. TRANSFER ROOM — ONE-CLICK MATCH ASKING PRICE + CONTRACT DURATION / PERKS / BONUSES (NO PLAYING TIME PROMISE!)
function renderTransfersScreen() {
  const negs = APP.negotiations, active = APP.activeNeg;
  const perksCatalog = APP.constants.contract_perks || [];
  const selectedPerks = new Set(active?.perks || []);

  return `
    <div class="grid-sidebar-split">
      <div class="card">
        <div class="card-header"><div class="card-title">Negotiations (${negs.length})</div></div>
        <div class="inbox-list">
          ${negs.length === 0 ? '<div class="text-muted">No negotiations yet. Open any player profile to Negotiate or Offer to Clubs!</div>' : negs.map((n) => `
            <div class="inbox-item ${active && active.id===n.id ? 'active' : ''}" data-select-neg="${n.id}">
              <div class="flex-between"><div class="inbox-subj">${esc(n.first_name)} ${esc(n.last_name)}</div><span class="badge ${n.stage==='completed'?'green':(n.stage==='collapsed'?'red':(n.direction==='sell'?'amber':'cyan'))}">${n.direction.toUpperCase()} • ${n.stage.toUpperCase()}</span></div>
              <div class="inbox-meta"><span>${esc(n.direction==='sell' ? n.buyer_name : (n.seller_name || 'Free Agent'))}</span><span>${fmtMoney(n.current_fee)}</span></div>
            </div>
          `).join('')}
        </div>
      </div>

      <div class="card">
        ${active ? `
          <div class="card-header">
            <div><div class="card-title">${active.direction==='sell' ? 'Incoming Bid (Sell & Haggle Up)' : 'Transfer & Contract Negotiation'}: ${esc(active.first_name)} ${esc(active.last_name)}</div><div class="text-muted" style="font-size:11px">${active.primary_position} • Age ${active.age} • ${esc(active.seller_name || 'Free Agent')} → ${esc(active.buyer_name)}</div></div>
            <span class="badge ${active.patience>=60?'green':(active.patience>=30?'amber':'red')}">Patience: ${active.patience}%</span>
          </div>
          <div class="bar mb-8"><div class="bar-fill" style="width:${active.patience}%;background:${active.patience>=60?'var(--accent)':(active.patience>=30?'var(--amber)':'var(--red)')}"></div></div>
          <div class="neg-log mb-8">${(active.history || []).map((line) => `<div>• ${esc(line)}</div>`).join('')}</div>

          ${active.stage === 'club' && active.direction === 'buy' ? `
            <div class="grid-3 mb-8">
              <div><div class="text-muted" style="font-size:10px">UPFRONT FEE (£)</div><input id="neg-fee" type="number" value="${active.current_fee || active.target_fee}" style="width:100%" /></div>
              <div><div class="text-muted" style="font-size:10px">INSTALLMENTS (£)</div><input id="neg-inst" type="number" value="${active.installments}" style="width:100%" /></div>
              <div><div class="text-muted" style="font-size:10px">SELL-ON (%)</div><input id="neg-sellon" type="number" min="0" max="40" value="${active.sell_on_pct}" style="width:100%" /></div>
            </div>
            <div class="flex-between" style="flex-wrap:wrap;gap:8px">
              <div class="flex">
                <span class="text-dim">Seller Asking:</span>
                <button class="btn sm amber" id="btn-fill-fee" title="Click to auto-fill asking price">⚡ ${fmtMoney(active.target_fee)} (Click to Fill)</button>
                <button class="btn sm primary" id="btn-accept-fee">✓ Match & Accept</button>
              </div>
              <div class="flex">
                <button class="btn danger sm" id="btn-neg-walk">Walk Away</button>
                <button class="btn primary" id="btn-neg-counter">Submit Counter</button>
              </div>
            </div>
          ` : ''}

          ${active.stage === 'agent' && active.direction === 'buy' ? `
            <div class="text-dim mb-8" style="font-size:11px">Contract Terms (No Playing-Time Promises — negotiate duration, weekly wage, bonuses & club support perks!):</div>
            <div class="grid-3 mb-8">
              <div><div class="text-muted" style="font-size:10px">WEEKLY WAGE (£)</div><input id="neg-wage" type="number" value="${active.current_wage || active.target_wage}" style="width:100%" /></div>
              <div><div class="text-muted" style="font-size:10px">CONTRACT DURATION</div><select id="neg-years" style="width:100%">${[1,2,3,4,5].map((y) => `<option value="${y}" ${(active.contract_years||3)===y?'selected':''}>${y} Year${y>1?'s':''}</option>`).join('')}</select></div>
              <div><div class="text-muted" style="font-size:10px">AGENT FEE (£)</div><input id="neg-agent" type="number" value="${active.agent_fee}" style="width:100%" /></div>
              <div><div class="text-muted" style="font-size:10px">SIGNING BONUS (£)</div><input id="neg-sbonus" type="number" value="${active.signing_bonus || 0}" style="width:100%" /></div>
              <div><div class="text-muted" style="font-size:10px">GOAL BONUS (£/goal)</div><input id="neg-gbonus" type="number" value="${active.goal_bonus || 0}" style="width:100%" /></div>
              <div><div class="text-muted" style="font-size:10px">APPEARANCE BONUS (£)</div><input id="neg-abonus" type="number" value="${active.appearance_bonus || 0}" style="width:100%" /></div>
            </div>
            <div class="card mb-8" style="background:var(--bg-2);padding:8px 10px">
              <div class="text-muted mb-8" style="font-size:10px;text-transform:uppercase">Club Support Perks & Conditions (Reduce Wage Demand & Boost Morale)</div>
              <div class="grid-2">
                ${perksCatalog.map((pk) => `
                  <label class="flex" style="font-size:11px;cursor:pointer" title="${esc(pk.desc)}">
                    <input type="checkbox" class="neg-perk" value="${pk.id}" ${selectedPerks.has(pk.id)?'checked':''} />
                    <span><strong>${esc(pk.label)}</strong> (${fmtMoney(pk.cost)}, -${Math.round(pk.wage_discount*100)}% wage)</span>
                  </label>
                `).join('')}
              </div>
            </div>
            <div class="flex-between" style="flex-wrap:wrap;gap:8px">
              <div class="flex">
                <span class="text-dim">Agent Demand:</span>
                <button class="btn sm amber" id="btn-fill-wage">⚡ ${fmtMoney(active.target_wage)}/wk (Click to Fill)</button>
                <button class="btn sm primary" id="btn-accept-wage">✓ Match & Sign</button>
              </div>
              <div class="flex">
                <button class="btn danger sm" id="btn-neg-walk">Walk Away</button>
                <button class="btn primary" id="btn-neg-counter">Offer Contract</button>
              </div>
            </div>
          ` : ''}

          ${active.stage === 'club' && active.direction === 'sell' ? `
            <div class="grid-2 mb-8">
              <div><div class="text-muted" style="font-size:10px">YOUR COUNTER-DEMAND (£)</div><input id="neg-fee" type="number" value="${Math.round(active.current_fee * 1.12)}" style="width:100%" /></div>
              <div style="display:flex;align-items:flex-end;gap:8px">
                <button class="btn primary" id="btn-neg-accept-sell">✓ Accept ${fmtMoney(active.current_fee)}</button>
                <button class="btn amber" id="btn-neg-counter">Counter Higher</button>
                <button class="btn danger sm" id="btn-neg-walk">Reject</button>
              </div>
            </div>
          ` : ''}

          ${active.stage === 'completed' ? `<div class="text-green" style="font-weight:700">✓ Deal Completed!</div>` : ''}
          ${active.stage === 'collapsed' ? `<div class="text-amber" style="font-weight:700">✕ Talks collapsed.</div>` : ''}
        ` : '<div class="text-muted">Select a negotiation on the left.</div>'}
      </div>
    </div>
  `;
}

// 10. INTERVIEWS & DATA HUB
function renderInterviewsScreen() {
  return `
    <div style="display:flex;flex-direction:column;gap:14px">
      ${APP.interviews.length === 0 ? '<div class="card text-muted">No press conferences yet.</div>' : ''}
      ${APP.interviews.map((iv) => `
        <div class="card">
          <div class="card-header"><div><div class="card-title">🎙 ${esc(iv.title)}</div><div class="text-muted" style="font-size:11px">${esc(iv.journalist)} • ${esc(iv.event_date)}</div></div><span class="badge ${iv.answered?'green':'purple'}">${iv.answered ? 'COMPLETED' : 'AWAITING RESPONSE'}</span></div>
          <div style="font-size:13px;font-style:italic;color:#f8fafc;margin-bottom:12px">"${esc(iv.question)}"</div>
          ${!iv.answered ? `
            <div style="display:flex;flex-direction:column;gap:6px;margin-bottom:12px">${(iv.options || []).map((o) => `<button class="btn" style="text-align:left;padding:8px 11px" data-iv-opt="${o.id}" data-iv-id="${iv.id}"><span class="badge cyan" style="margin-right:6px">${esc(o.tone)}</span> ${esc(o.text)}</button>`).join('')}</div>
            <div style="background:var(--bg-2);padding:10px;border-radius:6px">
              <div class="text-dim mb-8" style="font-size:11px">${esc(t('lbl_custom_answer'))}</div>
              <div class="flex"><input id="iv-custom-${iv.id}" placeholder="Type your own reply (EN / VI / FR)..." style="flex:1" /><button class="btn primary" data-iv-custom="${iv.id}">${esc(t('lbl_submit_answer'))}</button></div>
            </div>
          ` : `<div style="background:var(--bg-2);padding:10px;border-radius:6px;font-size:12px"><div><strong>Your Quote:</strong> "${esc(iv.user_answer)}"</div><div class="mt-8 text-cyan"><strong>Press Reaction:</strong> ${esc(iv.ai_reaction)}</div><div class="mt-8"><span class="badge green">${esc(iv.impact_summary)}</span></div></div>`}
        </div>
      `).join('')}
    </div>
  `;
}

function renderDataHubScreen() {
  const dh = APP.dataHub;
  if (!dh) return '<div class="card">Loading Data Hub...</div>';
  const radars = dh.player_radars || [];
  const p = radars[APP.selectedRadarIdx] || radars[0];
  return `
    <div class="grid-2">
      <div class="card"><div class="card-header"><div class="card-title">Club Shot Map (${dh.shots.length} Shots)</div><div class="flex" style="font-size:11px"><span class="text-green">● Goal</span><span class="text-cyan">● Saved</span><span class="text-muted">● Off Target</span></div></div><canvas id="shotmap-canvas" class="pitch-canvas" width="560" height="340"></canvas></div>
      <div class="card"><div class="card-header"><div class="card-title">Player Radar (1–100)</div><select id="radar-player-sel">${radars.map((rp, i) => `<option value="${i}" ${i===APP.selectedRadarIdx?'selected':''}>${esc(rp.name)} (${rp.pos}, CA ${rp.ca})</option>`).join('')}</select></div>${p ? renderRadarSVG(p) : ''}</div>
    </div>
    <div class="card mt-12"><div class="card-header"><div class="card-title">Recent Match xG & 1908 Weather Log</div></div><div class="table-wrap" style="max-height:220px"><table class="fm-table"><thead><tr><th>Date</th><th>Opp</th><th>Weather</th><th>Score</th><th>xGF</th><th>xGA</th><th>Poss</th></tr></thead><tbody>${dh.trend.length ? dh.trend.map((m) => `<tr><td>${esc(m.date)}</td><td><strong>${esc(m.opp)}</strong></td><td class="text-dim">${esc(m.weather || 'Dry')}</td><td><strong>${m.gf} - ${m.ga}</strong></td><td class="text-cyan">${m.xgf.toFixed(2)}</td><td class="text-amber">${m.xga.toFixed(2)}</td><td>${m.possession}%</td></tr>`).join('') : '<tr><td colspan="7" class="text-muted">Play matches to populate analytics!</td></tr>'}</tbody></table></div></div>
  `;
}

function renderRadarSVG(player) {
  const axes = Object.entries(player.axes), cx = 180, cy = 148, rMax = 104, n = axes.length;
  const pt = (idx, frac) => { const a = (Math.PI * 2 * idx) / n - Math.PI / 2; return [cx + Math.cos(a) * rMax * frac, cy + Math.sin(a) * rMax * frac]; };
  const gridPolys = [0.25, 0.5, 0.75, 1.0].map((f) => `<polygon points="${axes.map((_, i) => pt(i, f).join(',')).join(' ')}" fill="none" stroke="#334155" stroke-width="1"/>`).join('');
  const spokes = axes.map(([lbl], i) => { const [x, y] = pt(i, 1.0), [lx, ly] = pt(i, 1.18); return `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="#334155" stroke-width="1"/><text x="${lx}" y="${ly}" fill="#94a3b8" font-size="11" font-weight="600" text-anchor="middle" dominant-baseline="middle">${lbl}</text>`; }).join('');
  const valPts = axes.map(([, val], i) => pt(i, val / 100).join(',')).join(' ');
  return `<div class="flex" style="justify-content:space-around;flex-wrap:wrap"><svg width="360" height="296" viewBox="0 0 360 296">${gridPolys}${spokes}<polygon points="${valPts}" fill="rgba(16,185,129,0.28)" stroke="#10b981" stroke-width="2.5"/></svg><div style="min-width:170px"><div style="font-size:15px;font-weight:800">${esc(player.name)}${packBadge(player.origin_pack)}</div><div class="text-dim mb-8">${player.pos} • Age ${player.age} • CA ${player.ca}</div>${axes.map(([k, v]) => `<div class="attr-row"><span>${k}</span><strong class="text-cyan">${v}/100</strong></div>`).join('')}</div></div>`;
}

// ============================================================
// PLAYER PROFILE MODAL (FORM, CHEMISTRY, MEDICAL REHAB, PERKS, RENEW, OFFER TO CLUBS)
// ============================================================
async function openPlayerModal(playerId) {
  try {
    const { player: p } = await api(`/api/players/${playerId}`);
    const modalRoot = document.getElementById('modal-root');
    const sc = p.is_scouted;
    const perksCatalog = APP.constants.contract_perks || [];
    const renderAttrCol = (title, keys) => `<div><div style="font-weight:800;font-size:11px;text-transform:uppercase;color:var(--cyan);margin-bottom:6px">${title} (1–100)</div>${keys.map((k) => { const val = sc ? p[k] : (p.masked_attrs?.[k] || '?'); return `<div class="attr-row"><span>${attrLabel(k)}</span><span class="attr-box ${sc ? attrClass(val) : 'attr-masked'}">${val}</span></div>`; }).join('')}</div>`;

    const rehabPct = p.injury_total_days > 0 ? Math.max(5, Math.min(100, Math.round(((p.injury_total_days - p.injury_days) / p.injury_total_days) * 100))) : 100;

    modalRoot.innerHTML = `
      <div class="modal-backdrop" id="player-modal-bg">
        <div class="modal-box" onclick="event.stopPropagation()">
          <div class="flex-between" style="border-bottom:1px solid var(--border);padding-bottom:10px">
            <div class="flex">
              <span class="pos-pill ${posClass(p.primary_position)}" style="font-size:13px;padding:4px 8px">${esc(p.primary_position)}</span>
              <div>
                <div style="font-size:18px;font-weight:900">${esc(playerFullName(p))}${packBadge(p.origin_pack)}</div>
                <div class="text-dim" style="font-size:12px">${p.club_id ? `<span class="club-link" id="modal-club-link">${esc(p.club_name)}</span>` : 'Free Agent'} (${p.squad_status.toUpperCase()}) • ${esc(p.nation_name)} • Age ${p.age} • ${p.height_cm}cm • ${esc(p.preferred_foot)}</div>
              </div>
            </div>
            <button class="btn" id="btn-close-modal">✕ Close</button>
          </div>

          ${!sc ? `<div class="mt-8 flex-between" style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.4);padding:8px 12px;border-radius:6px"><div style="font-size:12px;color:#fde68a"><strong>1908 Blind Scouting:</strong> Exact 1–100 attributes hidden until scout travels by rail.</div>${p.scout_in_transit ? `<span class="badge amber">🚂 Due ${esc(p.scout_in_transit.arrival_date)}</span>` : `<button class="btn amber sm" id="btn-modal-scout">🚂 Dispatch Scout</button>`}</div>` : ''}

          ${p.injury_days > 0 || p.rehab_phase === 'match_sharpness' ? `
            <div class="mt-8" style="background:rgba(239,68,68,0.12);border:1px solid rgba(239,68,68,0.45);padding:9px 12px;border-radius:6px;font-size:12px">
              <div class="flex-between">
                <strong style="color:#fca5a5">🏥 Medical & Rehab: ${p.injury_days > 0 ? `${esc(p.injury_type)} (${p.injury_severity.toUpperCase()} — ${p.injury_days} days left)` : 'Returned to Training — Rebuilding Match Sharpness'}</strong>
                <span class="badge amber">Phase: ${esc(p.rehab_phase.toUpperCase())}</span>
              </div>
              <div class="bar mt-8"><div class="bar-fill" style="width:${rehabPct}%;background:var(--amber)"></div></div>
              <div class="text-dim mt-8" style="font-size:11px">Psychological & Form Effect: Morale ${p.morale}% • Match Sharpness ${p.sharpness}% • Rushing back before 78% sharpness risks re-injury.</div>
            </div>
          ` : ''}

          <div class="grid-3 mt-12" style="background:var(--bg-2);padding:10px;border-radius:6px">
            <div><span class="text-muted">CA / PA:</span> ${sc ? `<strong>${p.ca}</strong> / <strong class="text-cyan">${p.pa}</strong>` : `<span class="attr-masked">${esc(p.ca_display)} / ?</span>`}</div>
            <div><span class="text-muted">Form / Chem / Tac:</span> <span class="badge ${p.form_color||''}">${esc(p.form_label)}</span> • Chem <strong>${p.team_chemistry}%</strong></div>
            <div><span class="text-muted">Contract:</span> <strong class="text-green">${fmtMoney(p.wage)}/wk</strong> until <strong>${esc(p.contract_expiry)}</strong> (${p.retained_status})</div>
          </div>

          ${sc && p.unique_skills?.length ? `<div class="flex mt-8" style="flex-wrap:wrap;gap:8px"><span class="text-muted" style="font-size:11px">Unique Skills:</span>${p.unique_skills.map((sk) => `<span class="skill-chip" title="${esc(APP.constants.unique_skills_info?.[sk]?.desc || '')}">✦ ${esc(sk)}</span>`).join('')}</div>` : ''}
          ${sc && p.press_report ? `<div class="mt-8" style="background:rgba(56,189,248,0.10);border:1px solid rgba(56,189,248,0.3);padding:8px 11px;border-radius:6px;font-size:12px;color:#e0f2fe"><strong>📰 Press Dossier:</strong> ${esc(p.press_report)}</div>` : ''}
          ${p.contract_perks?.length ? `<div class="flex mt-8" style="flex-wrap:wrap"><span class="text-muted" style="font-size:11px">Active Contract Perks:</span>${p.contract_perks.map((pk) => `<span class="badge green">${esc(pk)}</span>`).join('')}</div>` : ''}

          <div class="attr-grid-3">
            ${p.primary_position === 'GK' ? renderAttrCol('Goalkeeping', [...APP.constants.gk_attrs, 'first_touch', 'passing', 'free_kick', 'penalty_taking']) : renderAttrCol('Technical', APP.constants.technical_attrs)}
            ${renderAttrCol('Mental', APP.constants.mental_attrs)}
            ${renderAttrCol('Physical', APP.constants.physical_attrs)}
          </div>

          ${p.is_loaned_in_to_user ? `
            <div class="card mt-12" style="background:rgba(56,189,248,0.10);border-color:rgba(56,189,248,0.4)">
              <div class="flex-between">
                <div><strong>📋 On Loan from ${esc(p.parent_club_name || 'Parent Club')}</strong> • Until ${esc(p.loan_expiry)} • Wage Share: ${p.loan_wage_pct}%</div>
                ${p.loan_option_to_buy > 0 ? `<button class="btn primary sm" id="btn-loan-buy-opt">✓ Exercise Buy Option (${fmtMoney(p.loan_option_to_buy)})</button>` : '<span class="badge cyan">Standard Loan</span>'}
              </div>
            </div>
          ` : ''}

          ${p.is_user_owned_loaned_out ? `
            <div class="card mt-12" style="background:rgba(168,85,247,0.12);border-color:rgba(168,85,247,0.4)">
              <div class="flex-between">
                <div><strong>📋 Currently Loaned Out to ${esc(p.club_name)}</strong> • Until ${esc(p.loan_expiry)}</div>
                <button class="btn amber sm" id="btn-modal-recall">↩ Recall from Loan</button>
              </div>
            </div>
          ` : ''}

          ${p.is_user_player && !p.is_loaned_in_to_user ? `
            <div class="grid-3 mt-12">
              <div class="card" style="background:var(--bg-2)">
                <div class="card-header"><div class="card-title">Sell Player</div></div>
                <div class="flex mb-8"><input id="offer-ask" type="number" value="${Math.round(p.market_value * 1.15)}" style="flex:1;min-width:0" /><button class="btn primary sm" id="btn-offer-clubs">📢 Sell</button></div>
                <button class="btn danger sm" id="btn-release-reg" style="width:100%">Release Registration</button>
              </div>
              <div class="card" style="background:var(--bg-2)">
                <div class="card-header"><div class="card-title">📋 Offer for Loan (OUT)</div></div>
                <div class="grid-2 mb-8">
                  <input id="lout-fee" type="number" value="0" placeholder="Loan Fee £" />
                  <input id="lout-wpct" type="number" min="20" max="100" value="80" placeholder="Wage %" />
                </div>
                <button class="btn cyan sm" id="btn-offer-loan" style="width:100%">Find Interested Loan Clubs</button>
                <div id="loan-out-offers" class="mt-8" style="display:flex;flex-direction:column;gap:4px"></div>
              </div>
              <div class="card" style="background:var(--bg-2)">
                <div class="card-header"><div class="card-title">Renew Contract</div></div>
                <div class="grid-2 mb-8">
                  <input id="ren-wage" type="number" value="${Math.round(p.wage * 1.15)}" placeholder="Wage/wk" />
                  <select id="ren-years">${[1,2,3,4,5].map((y) => `<option value="${y}" ${y===3?'selected':''}>${y} Yrs</option>`).join('')}</select>
                </div>
                <div class="flex mb-8" style="flex-wrap:wrap;gap:4px">
                  ${perksCatalog.slice(0, 2).map((pk) => `<label style="font-size:10px;display:flex;gap:3px;align-items:center"><input type="checkbox" class="ren-perk" value="${pk.id}"/>${esc(pk.label)}</label>`).join('')}
                </div>
                <button class="btn primary sm" id="btn-renew-contract" style="width:100%">Sign Renewal</button>
              </div>
            </div>
          ` : (!p.is_user_player && !p.is_user_owned_loaned_out ? `
            <div class="grid-2 mt-12">
              <div class="card" style="background:var(--bg-2)">
                <div class="card-header"><div class="card-title">🤝 Buy Transfer (Haggle / Ép giá)</div><span class="text-green">${fmtMoney(APP.state.club.transfer_budget)}</span></div>
                <div class="grid-3 mb-8">
                  <div><div class="text-muted" style="font-size:10px">FEE (£)</div><input id="bid-fee" type="number" value="${Math.round(p.market_value * 0.95)}" style="width:100%" /></div>
                  <div><div class="text-muted" style="font-size:10px">INST (£)</div><input id="bid-inst" type="number" value="0" style="width:100%" /></div>
                  <div><div class="text-muted" style="font-size:10px">SELL-ON %</div><input id="bid-sellon" type="number" min="0" max="40" value="10" style="width:100%" /></div>
                </div>
                <button class="btn primary" id="btn-start-neg" style="width:100%">Open Negotiation Table →</button>
              </div>
              <div class="card" style="background:var(--bg-2)">
                <div class="card-header"><div class="card-title">📋 Loan IN Offer</div><span class="badge cyan">Borrow</span></div>
                <div class="grid-3 mb-8">
                  <div><div class="text-muted" style="font-size:10px">LOAN FEE (£)</div><input id="lin-fee" type="number" value="${Math.round(p.market_value * 0.05)}" style="width:100%" /></div>
                  <div><div class="text-muted" style="font-size:10px">WAGE %</div><input id="lin-wpct" type="number" min="20" max="100" value="100" style="width:100%" /></div>
                  <div><div class="text-muted" style="font-size:10px">OPT BUY (£)</div><input id="lin-opt" type="number" value="0" style="width:100%" /></div>
                </div>
                <div class="flex-between">
                  <select id="lin-dur" style="width:110px"><option value="1">1 Season</option><option value="2">2 Seasons</option></select>
                  <button class="btn amber" id="btn-loan-in">Submit Loan Offer</button>
                </div>
              </div>
            </div>
          ` : '')}
        </div>
      </div>
    `;

    const close = () => { modalRoot.innerHTML = ''; };
    document.getElementById('player-modal-bg').addEventListener('click', close);
    document.getElementById('btn-close-modal').addEventListener('click', close);
    document.getElementById('modal-club-link')?.addEventListener('click', () => { close(); openClubPage(p.club_id); });
    document.getElementById('btn-modal-scout')?.addEventListener('click', async () => {
      try { const res = await api('/api/scouting/dispatch', { method: 'POST', body: JSON.stringify({ player_id: p.id }) }); APP.state = res.state; toast(res.message); openPlayerModal(p.id); } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-offer-clubs')?.addEventListener('click', async () => {
      try { const res = await api(`/api/players/${p.id}/offer-clubs`, { method: 'POST', body: JSON.stringify({ asking_price: Number(document.getElementById('offer-ask').value) }) }); APP.state = res.state; toast(res.message); close(); if (res.offers?.length) await navigate('transfers'); } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-release-reg')?.addEventListener('click', async () => {
      try { const res = await api(`/api/players/${p.id}/release`, { method: 'POST' }); APP.state = res.state; toast(res.message); close(); await loadScreenData(APP.screen); render(); } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-renew-contract')?.addEventListener('click', async () => {
      try {
        const perks = [...document.querySelectorAll('.ren-perk:checked')].map((el) => el.value);
        const res = await api(`/api/players/${p.id}/renew`, {
          method: 'POST',
          body: JSON.stringify({ wage: Number(document.getElementById('ren-wage').value), contract_years: Number(document.getElementById('ren-years').value), perks }),
        });
        toast(res.reason, !res.ok);
        if (res.ok) { APP.state = res.state; close(); await loadScreenData(APP.screen); render(); }
      } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-start-neg')?.addEventListener('click', async () => {
      try {
        const res = await api('/api/negotiations/start', { method: 'POST', body: JSON.stringify({ player_id: p.id, fee: Number(document.getElementById('bid-fee').value), installments: Number(document.getElementById('bid-inst').value), sell_on_pct: Number(document.getElementById('bid-sellon').value) }) });
        APP.state = res.state; APP.activeNeg = res.negotiation; close(); await navigate('transfers');
      } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-loan-in')?.addEventListener('click', async () => {
      try {
        const res = await api('/api/loans/in', {
          method: 'POST',
          body: JSON.stringify({
            player_id: p.id,
            loan_fee: Number(document.getElementById('lin-fee').value),
            wage_pct: Number(document.getElementById('lin-wpct').value),
            option_to_buy: Number(document.getElementById('lin-opt').value),
            duration_seasons: Number(document.getElementById('lin-dur').value),
          }),
        });
        toast(res.reason, !res.accepted);
        if (res.accepted) { APP.state = res.state; close(); await loadScreenData(APP.screen); render(); }
      } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-offer-loan')?.addEventListener('click', async () => {
      try {
        const res = await api('/api/loans/offer-out', {
          method: 'POST',
          body: JSON.stringify({
            player_id: p.id,
            loan_fee: Number(document.getElementById('lout-fee').value),
            wage_pct: Number(document.getElementById('lout-wpct').value),
          }),
        });
        toast(res.message, !res.offers?.length);
        const box = document.getElementById('loan-out-offers');
        if (box && res.offers?.length) {
          box.innerHTML = res.offers.map((o) => `
            <div class="flex-between" style="background:var(--bg-1);padding:5px 7px;border-radius:4px;font-size:11px">
              <span><strong>${esc(o.club_name)}</strong> (${o.wage_pct}% wage, ${fmtMoney(o.loan_fee)})</span>
              <button class="btn sm primary" data-send-loan="${o.club_id}" data-lfee="${o.loan_fee}" data-lwp="${o.wage_pct}">Send →</button>
            </div>
          `).join('');
          box.querySelectorAll('[data-send-loan]').forEach((b) => b.addEventListener('click', async () => {
            try {
              const r2 = await api('/api/loans/accept-out', {
                method: 'POST',
                body: JSON.stringify({ player_id: p.id, borrowing_club_id: Number(b.dataset.sendLoan), loan_fee: Number(b.dataset.lfee), wage_pct: Number(b.dataset.lwp) }),
              });
              APP.state = r2.state; toast(r2.message); close(); await loadScreenData(APP.screen); render();
            } catch (err) { toast(err.message, true); }
          }));
        }
      } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-modal-recall')?.addEventListener('click', async () => {
      try { const res = await api('/api/loans/recall', { method: 'POST', body: JSON.stringify({ player_id: p.id }) }); APP.state = res.state; toast(res.message); close(); await loadScreenData(APP.screen); render(); } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-loan-buy-opt')?.addEventListener('click', async () => {
      try { const res = await api('/api/loans/buy-option', { method: 'POST', body: JSON.stringify({ player_id: p.id }) }); APP.state = res.state; toast(res.message); close(); await loadScreenData(APP.screen); render(); } catch (e) { toast(e.message, true); }
    });
  } catch (e) { toast(e.message, true); }
}

function openCsvImportModal() {
  const modalRoot = document.getElementById('modal-root');
  const sample = `first_name,last_name,nation_code,club_short,squad_status,age,primary_position,secondary_positions,ca,pa,height_cm,preferred_foot,finishing,passing,dribbling,vision,pace,tackling,traits,unique_skills,pack_notes\nLamine,Example,ESP,BAR,senior,18,AMR,AML,164,196,180,Left,78,86,94,88,86,32,Cuts Inside From Both Wings|Curls Ball,,Imported Real DB`;
  modalRoot.innerHTML = `<div class="modal-backdrop" id="csv-modal-bg"><div class="modal-box" style="width:760px" onclick="event.stopPropagation()"><div class="flex-between mb-8"><div class="card-title">Import CSV Database</div><button class="btn" id="btn-close-csv">✕ Close</button></div><textarea id="csv-input" rows="8" style="width:100%;font-family:Consolas,monospace;font-size:11px">${sample}</textarea><div class="flex-between mt-8"><input id="csv-pack-name" value="real_import" /><button class="btn primary" id="btn-run-csv">Import</button></div></div></div>`;
  const close = () => { modalRoot.innerHTML = ''; };
  document.getElementById('csv-modal-bg').addEventListener('click', close);
  document.getElementById('btn-close-csv').addEventListener('click', close);
  document.getElementById('btn-run-csv').addEventListener('click', async () => {
    try { const res = await api('/api/database/import-csv', { method: 'POST', body: JSON.stringify({ csv_text: document.getElementById('csv-input').value, origin_pack: document.getElementById('csv-pack-name').value || 'real_import' }) }); toast(`Imported ${res.imported} player(s)!`); close(); await runScoutingSearch(); render(); } catch (e) { toast(e.message, true); }
  });
}

// ============================================================
// EVENT BINDING & LIVE MATCH ENGINE LOOP
// ============================================================
function bindShellEvents() {
  document.querySelectorAll('[data-nav]').forEach((el) => el.addEventListener('click', () => {
    if (el.dataset.nav === 'club') openClubPage(APP.state.club.id);
    else navigate(el.dataset.nav);
  }));
  document.querySelectorAll('[data-open-club]').forEach((el) => el.addEventListener('click', () => openClubPage(el.dataset.openClub)));
  document.querySelectorAll('[data-set-lang]').forEach((b) => b.addEventListener('click', async () => {
    APP.lang = b.dataset.setLang;
    APP.state = (await api('/api/game/settings', { method: 'POST', body: JSON.stringify({ language: APP.lang }) })).state;
    render();
  }));
  document.querySelectorAll('[data-set-namemode]').forEach((b) => b.addEventListener('click', async () => {
    APP.state = (await api('/api/game/settings', { method: 'POST', body: JSON.stringify({ name_mode: b.dataset.setNamemode }) })).state;
    await loadScreenData(APP.screen); render();
  }));
  document.querySelectorAll('[data-union-act]').forEach((b) => b.addEventListener('click', async () => {
    const res = await api('/api/union/resolve', { method: 'POST', body: JSON.stringify({ action: b.dataset.unionAct }) });
    APP.state = res.state; toast(res.message); await loadScreenData(APP.screen); render();
  }));
  document.getElementById('btn-open-saves')?.addEventListener('click', async () => { stopMatchPlayback(); APP.loaded = false; APP.startTab = 'saves'; APP.saves = (await api('/api/saves')).saves; render(); });
  document.getElementById('btn-open-newgame')?.addEventListener('click', async () => { stopMatchPlayback(); APP.loaded = false; APP.startTab = 'new'; APP.saves = (await api('/api/saves')).saves; render(); });
  document.getElementById('btn-continue')?.addEventListener('click', async () => {
    if (APP.state.is_matchday && APP.state.next_fixture) {
      APP.tempMatchTactic = null;
      await navigate('match');
      return;
    }
    try {
      const res = await api('/api/world/continue', { method: 'POST', body: JSON.stringify({ max_days: 14 }) });
      APP.state = res.state;
      if (res.reports_delivered > 0) toast(`✉ ${res.reports_delivered} Scout Letter(s) arrived!`);
      if (res.pending_user_fixture) toast(`Match Day! Prepare your temporary lineup vs ${res.pending_user_fixture.home_name === APP.state.club.name ? res.pending_user_fixture.away_name : res.pending_user_fixture.home_name}`);
      else toast(`Advanced ${res.days_advanced} day(s) • ${res.matches_simulated} matches simulated.`);
      await loadScreenData(APP.screen); render();
    } catch (e) { toast(e.message, true); }
  });
}

async function startLiveMatch(fixtureId, tempTactic = null) {
  try {
    const res = await api('/api/match/start', { method: 'POST', body: JSON.stringify({ fixture_id: fixtureId, temp_tactic: tempTactic }) });
    APP.matchSnap = res.match; APP.screen = 'match'; APP.matchPlaying = false; render();
  } catch (e) { toast(e.message, true); }
}

function startMatchPlayback() {
  if (APP.matchPlaying || !APP.matchSnap || APP.matchSnap.finished) return;
  APP.matchPlaying = true;
  if (APP.matchPitch) APP.matchPitch.startLoop();
  const stepFn = async () => {
    if (!APP.matchPlaying || !APP.matchSnap || APP.matchSnap.finished) { stopMatchPlayback(); return; }
    try {
      const prevGoals = APP.matchSnap.home.goals + APP.matchSnap.away.goals;
      const ticks = APP.matchSpeed === 4 ? 12 : (APP.matchSpeed === 2 ? 6 : 3);
      const res = await api('/api/match/step', { method: 'POST', body: JSON.stringify({ ticks }) });
      const m = res.match;
      let goalBanner = '';
      if (m.home.goals + m.away.goals > prevGoals) {
        const lg = [...m.events].reverse().find((e) => e.event_type === 'goal');
        goalBanner = lg ? lg.description.split('[')[0].trim() : 'GOAL!';
      }
      APP.matchSnap = m;
      if (APP.matchPitch && m.frames) APP.matchPitch.pushFrames(m.frames, goalBanner);
      if (m.finished) { stopMatchPlayback(); await refreshState(); render(); toast(`Full-Time: ${m.home.short_name} ${m.home.goals} - ${m.away.goals} ${m.away.short_name}`); return; }
      updateLiveMatchDOM();
      APP.matchTimer = setTimeout(stepFn, APP.matchSpeed === 4 ? 160 : (APP.matchSpeed === 2 ? 220 : 300));
    } catch (e) { stopMatchPlayback(); toast(e.message, true); }
  };
  stepFn(); updateMatchToggleBtn();
}

function stopMatchPlayback() { APP.matchPlaying = false; if (APP.matchTimer) { clearTimeout(APP.matchTimer); APP.matchTimer = null; } updateMatchToggleBtn(); }
function updateMatchToggleBtn() { const b = document.getElementById('btn-match-toggle'); if (b) b.textContent = APP.matchPlaying ? '❚❚ Pause' : '▶ Play'; }
function updateLiveMatchDOM() {
  const m = APP.matchSnap; if (!m) return;
  const sc = document.querySelector('.sb-score'), ck = document.querySelector('.sb-clock');
  if (sc) sc.textContent = `${m.home.goals} - ${m.away.goals}`;
  if (ck) ck.textContent = m.finished ? 'FULL TIME' : `${m.minute}'`;
  const commBox = document.querySelector('.commentary-box');
  if (commBox) commBox.innerHTML = [...m.commentary].reverse().map((cm) => `<div class="comm-line ${cm.type || ''}"><strong>${cm.minute}'</strong> ${esc(cm.text)}</div>`).join('');
}

function bindScreenEvents() {
  document.querySelectorAll('[data-open-player]').forEach((el) => el.addEventListener('click', () => openPlayerModal(Number(el.dataset.openPlayer))));

  if (APP.screen === 'inbox') {
    document.querySelectorAll('[data-msg-id]').forEach((el) => el.addEventListener('click', async () => {
      const id = Number(el.dataset.msgId); APP.selectedMsgId = id;
      const msg = APP.inboxMsgs.find((m) => m.id === id);
      if (msg && !msg.is_read) { msg.is_read = 1; await api(`/api/inbox/${id}/read`, { method: 'POST' }); await refreshState(); }
      render();
    }));
    document.getElementById('btn-go-match')?.addEventListener('click', () => { APP.tempMatchTactic = null; navigate('match'); });
    document.getElementById('btn-quick-ir')?.addEventListener('click', async () => {
      if (!APP.state.next_fixture) return;
      const res = await api('/api/match/instant', { method: 'POST', body: JSON.stringify({ fixture_id: APP.state.next_fixture.id }) });
      APP.state = res.state; APP.matchSnap = null; await loadScreenData('inbox'); render();
      toast(`Result: ${res.match.home.short_name} ${res.match.home.goals} - ${res.match.away.goals} ${res.match.away.short_name}`);
    });
    document.querySelectorAll('[data-team-talk]').forEach((b) => b.addEventListener('click', async () => toast((await api('/api/club/team-talk', { method: 'POST', body: JSON.stringify({ tone: b.dataset.teamTalk }) })).feedback)));
    document.getElementById('btn-open-press')?.addEventListener('click', () => navigate('interviews'));
  }

  if (APP.screen === 'club') document.querySelectorAll('[data-club-sq]').forEach((b) => b.addEventListener('click', () => { APP.clubSquadTab = b.dataset.clubSq; render(); }));

  if (APP.screen === 'squad' || APP.screen === 'academy') {
    document.getElementById('sq-q')?.addEventListener('input', (e) => { APP.squadFilter.q = e.target.value; render(); });
    document.getElementById('sq-pos')?.addEventListener('change', (e) => { APP.squadFilter.pos = e.target.value; render(); });
    document.querySelectorAll('[data-sq-sort]').forEach((th) => th.addEventListener('click', () => {
      const c = th.dataset.sqSort; APP.squadSort = { col: c, dir: APP.squadSort.col === c && APP.squadSort.dir === 'desc' ? 'asc' : 'desc' }; render();
    }));
    document.querySelectorAll('[data-sq-tab]').forEach((b) => b.addEventListener('click', async () => {
      APP.squadTab = b.dataset.sqTab; APP.squadPlayers = (await api(`/api/club/${APP.state.club.id}/squad?status=${APP.squadTab}`)).players;
      APP.screen = (APP.squadTab === 'u15' || APP.squadTab === 'u18') ? 'academy' : 'squad'; render();
    }));
    document.querySelectorAll('[data-move-pid]').forEach((b) => b.addEventListener('click', async () => {
      try { await api(`/api/players/${b.dataset.movePid}/move`, { method: 'POST', body: JSON.stringify({ squad_status: b.dataset.moveTo }) }); await refreshState(); await loadScreenData(APP.screen); render(); toast(`Moved to ${b.dataset.moveTo.toUpperCase()}`); } catch (e) { toast(e.message, true); }
    }));
    document.querySelectorAll('[data-recall-pid]').forEach((b) => b.addEventListener('click', async () => {
      try { const res = await api('/api/loans/recall', { method: 'POST', body: JSON.stringify({ player_id: Number(b.dataset.recallPid) }) }); APP.state = res.state; await loadScreenData(APP.screen); render(); toast(res.message); } catch (e) { toast(e.message, true); }
    }));
    document.querySelectorAll('.train-sel').forEach((sel) => sel.addEventListener('change', async () => {
      await api(`/api/players/${sel.dataset.trainPid}/training`, { method: 'POST', body: JSON.stringify({ training_focus: sel.value }) }); toast(`Training: ${sel.value}`);
    }));
  }

  if (APP.screen === 'tactics' && APP.tacticsData) {
    const tac = APP.tacticsData.tactic;
    const canvas = document.getElementById('tactics-pitch');
    if (canvas) {
      const pMap = new Map(APP.tacticsData.players.map((p) => [p.id, { ...p, last_name: p.display_last_name || p.last_name }]));
      renderTacticsPitch(canvas, APP.constants.formations[tac.formation] || APP.constants.formations['4-2-3-1'], tac.slots, pMap, APP.state.club.primary_color);
    }
    const refreshSlotRank = async (idx) => {
      const sl = tac.slots[idx];
      const res = await api('/api/tactics/fit-ranking', { method: 'POST', body: JSON.stringify({ pos: sl.pos, role: sl.role, duty: sl.duty }) });
      APP.tacticsData.slot_rankings[idx] = res.ranked;
    };
    document.getElementById('tac-formation')?.addEventListener('change', async (e) => {
      const nf = e.target.value; tac.formation = nf;
      tac.slots = APP.constants.formations[nf].map((fc, i) => ({ slot: i, pos: fc.pos, role: fc.default_role, duty: fc.default_duty, player_id: tac.slots[i]?.player_id || null }));
      await Promise.all(tac.slots.map((_, i) => refreshSlotRank(i)));
      render();
    });
    document.getElementById('tac-preset')?.addEventListener('change', (e) => { tac.preset = e.target.value; Object.assign(tac, APP.constants.tactical_presets[tac.preset]); render(); });
    document.getElementById('tac-mentality')?.addEventListener('change', (e) => { tac.mentality = e.target.value; });
    document.getElementById('tac-tempo')?.addEventListener('input', (e) => { tac.tempo = Number(e.target.value); });
    document.getElementById('tac-pass')?.addEventListener('input', (e) => { tac.passing_directness = Number(e.target.value); });
    document.getElementById('tac-press')?.addEventListener('input', (e) => { tac.pressing_intensity = Number(e.target.value); });
    document.getElementById('tac-dline')?.addEventListener('input', (e) => { tac.defensive_line = Number(e.target.value); });
    document.getElementById('tac-width')?.addEventListener('input', (e) => { tac.width = Number(e.target.value); });
    document.getElementById('tac-cp')?.addEventListener('change', (e) => { tac.counter_press = e.target.checked; });
    document.getElementById('tac-ca')?.addEventListener('change', (e) => { tac.counter_attack = e.target.checked; });
    document.getElementById('tac-wbib')?.addEventListener('change', (e) => { tac.work_ball_into_box = e.target.checked; });
    document.getElementById('tac-pood')?.addEventListener('change', (e) => { tac.play_out_of_defence = e.target.checked; });
    document.querySelectorAll('.slot-player').forEach((sel) => sel.addEventListener('change', () => { tac.slots[Number(sel.dataset.slot)].player_id = Number(sel.value); render(); }));
    document.querySelectorAll('.slot-role').forEach((sel) => sel.addEventListener('change', async () => {
      const idx = Number(sel.dataset.slot), slot = tac.slots[idx]; slot.role = sel.value;
      const ro = (APP.constants.roles_by_position[slot.pos] || []).find((r) => r.role === slot.role);
      if (ro && !ro.duties.includes(slot.duty)) slot.duty = ro.duties[0];
      await refreshSlotRank(idx); render();
    }));
    document.querySelectorAll('.slot-duty').forEach((sel) => sel.addEventListener('change', async () => {
      const idx = Number(sel.dataset.slot); tac.slots[idx].duty = sel.value; await refreshSlotRank(idx); render();
    }));
    document.querySelectorAll('[data-toggle-bench]').forEach((b) => b.addEventListener('click', () => {
      const pid = Number(b.dataset.toggleBench); tac.bench_ids = tac.bench_ids || [];
      if (tac.bench_ids.includes(pid)) tac.bench_ids = tac.bench_ids.filter((x) => x !== pid);
      else if (tac.bench_ids.length < 7) tac.bench_ids.push(pid);
      else toast('Max 7 players on bench!', true);
      render();
    }));
    document.getElementById('btn-autopick')?.addEventListener('click', async () => {
      await api('/api/tactics/auto-pick', { method: 'POST', body: JSON.stringify({ save: true }) });
      APP.tacticsData = await api('/api/tactics'); render(); toast('Auto-picked by Role Suitability!');
    });
    document.getElementById('btn-save-tactics')?.addEventListener('click', async () => {
      await api('/api/tactics', { method: 'POST', body: JSON.stringify({ tactic: tac }) }); toast('Default Club Tactics saved!');
    });
  }

  if (APP.screen === 'delegation') {
    document.querySelectorAll('[data-deleg-preset]').forEach((el) => el.addEventListener('click', async () => {
      const res = await api('/api/delegation', { method: 'POST', body: JSON.stringify({ preset: el.dataset.delegPreset }) });
      APP.delegation = res.delegation; APP.state = res.state; render(); toast(`Switched to ${el.dataset.delegPreset}`);
    }));
    document.querySelectorAll('[data-deleg-key]').forEach((b) => b.addEventListener('click', async () => {
      const res = await api('/api/delegation', { method: 'POST', body: JSON.stringify({ [b.dataset.delegKey]: b.dataset.delegVal }) });
      APP.delegation = res.delegation; APP.state = res.state; render();
    }));
  }

  if (APP.screen === 'match') {
    // Temporary Pre-Match Lineup controls
    document.querySelectorAll('.temp-slot-player').forEach((sel) => sel.addEventListener('change', () => {
      if (APP.tempMatchTactic) APP.tempMatchTactic.slots[Number(sel.dataset.tslot)].player_id = Number(sel.value);
      render();
    }));
    document.querySelectorAll('[data-temp-bench]').forEach((b) => b.addEventListener('click', () => {
      if (!APP.tempMatchTactic) return;
      const pid = Number(b.dataset.tempBench); APP.tempMatchTactic.bench_ids = APP.tempMatchTactic.bench_ids || [];
      if (APP.tempMatchTactic.bench_ids.includes(pid)) APP.tempMatchTactic.bench_ids = APP.tempMatchTactic.bench_ids.filter((x) => x !== pid);
      else if (APP.tempMatchTactic.bench_ids.length < 7) APP.tempMatchTactic.bench_ids.push(pid);
      else toast('Max 7 subs!', true);
      render();
    }));
    document.getElementById('btn-temp-reset')?.addEventListener('click', () => {
      APP.tempMatchTactic = JSON.parse(JSON.stringify(APP.tacticsData.tactic)); render();
    });
    document.getElementById('btn-kickoff-2d')?.addEventListener('click', () => {
      if (APP.state.next_fixture) startLiveMatch(APP.state.next_fixture.id, APP.tempMatchTactic);
    });
    document.getElementById('btn-instant-result')?.addEventListener('click', async () => {
      if (!APP.state.next_fixture) return;
      const res = await api('/api/match/instant', { method: 'POST', body: JSON.stringify({ fixture_id: APP.state.next_fixture.id, temp_tactic: APP.tempMatchTactic }) });
      APP.matchSnap = res.match; APP.state = res.state; APP.tempMatchTactic = null; render();
    });

    const canvas = document.getElementById('match-canvas');
    if (canvas && APP.matchSnap) {
      if (APP.matchPitch) APP.matchPitch.stopLoop();
      APP.matchPitch = new MatchPitch2D(canvas);
      APP.matchPitch.setTeamColors(APP.matchSnap.home, APP.matchSnap.away);
      APP.matchPitch.setImmediateFrame(APP.matchSnap.frame);
      if (APP.matchPlaying) APP.matchPitch.startLoop();
    }
    document.getElementById('btn-match-toggle')?.addEventListener('click', () => { if (APP.matchPlaying) stopMatchPlayback(); else startMatchPlayback(); });
    document.querySelectorAll('[data-spd]').forEach((b) => b.addEventListener('click', () => { APP.matchSpeed = Number(b.dataset.spd); render(); }));
    document.getElementById('btn-match-ir')?.addEventListener('click', async () => {
      stopMatchPlayback();
      const res = await api('/api/match/instant', { method: 'POST', body: JSON.stringify({}) });
      APP.matchSnap = res.match; APP.state = res.state; APP.tempMatchTactic = null; render();
    });
    document.getElementById('btn-match-exit')?.addEventListener('click', async () => {
      stopMatchPlayback(); if (APP.matchPitch) APP.matchPitch.stopLoop();
      APP.matchSnap = null; APP.tempMatchTactic = null; await refreshState(); await navigate('inbox');
    });
    document.querySelectorAll('[data-shout]').forEach((b) => b.addEventListener('click', async () => {
      const res = await api('/api/match/shout', { method: 'POST', body: JSON.stringify({ shout_id: b.dataset.shout }) });
      APP.matchSnap = res.match; updateLiveMatchDOM(); toast(res.message);
    }));
    document.getElementById('live-mentality')?.addEventListener('change', async (e) => { APP.matchSnap = (await api('/api/match/tactic', { method: 'POST', body: JSON.stringify({ mentality: e.target.value }) })).match; updateLiveMatchDOM(); });
    document.getElementById('live-preset')?.addEventListener('change', async (e) => { APP.matchSnap = (await api('/api/match/tactic', { method: 'POST', body: JSON.stringify({ preset: e.target.value }) })).match; updateLiveMatchDOM(); });
    document.getElementById('btn-make-sub')?.addEventListener('click', async () => {
      try {
        const res = await api('/api/match/sub', { method: 'POST', body: JSON.stringify({ out_player_id: Number(document.getElementById('sub-out').value), in_player_id: Number(document.getElementById('sub-in').value) }) });
        APP.matchSnap = res.match; render(); toast(`Sub: ${res.sub.in} ON`);
      } catch (e) { toast(e.message, true); }
    });
    document.getElementById('btn-swap-pos')?.addEventListener('click', async () => {
      try {
        const res = await api('/api/match/swap-positions', { method: 'POST', body: JSON.stringify({ player_a_id: Number(document.getElementById('swap-a').value), player_b_id: Number(document.getElementById('swap-b').value) }) });
        APP.matchSnap = res.match; render(); toast(res.message);
      } catch (e) { toast(e.message, true); }
    });
  }

  if (APP.screen === 'competitions') {
    document.getElementById('comp-selector')?.addEventListener('change', async (e) => { APP.selectedCompId = Number(e.target.value); APP.compDetail = await api(`/api/competitions/${APP.selectedCompId}/table`); render(); });
    document.querySelectorAll('[data-cp-sort]').forEach((th) => th.addEventListener('click', () => {
      const c = th.dataset.cpSort; APP.compSort = { col: c, dir: APP.compSort.col === c && APP.compSort.dir === 'desc' ? 'asc' : 'desc' }; render();
    }));
  }

  if (APP.screen === 'scouting') {
    const syncAndSearch = async () => {
      APP.scoutingFilters = { ...APP.scoutingFilters, q: document.getElementById('sc-q').value, pos: document.getElementById('sc-pos').value, pack: document.getElementById('sc-pack').value, status: document.getElementById('sc-status').value, min_age: document.getElementById('sc-min-age').value, max_age: document.getElementById('sc-max-age').value, min_ca: document.getElementById('sc-min-ca').value };
      await runScoutingSearch(); render();
    };
    document.getElementById('btn-sc-go')?.addEventListener('click', syncAndSearch);
    document.getElementById('sc-q')?.addEventListener('keydown', (e) => { if (e.key === 'Enter') syncAndSearch(); });
    ['sc-pos', 'sc-pack', 'sc-status'].forEach((id) => document.getElementById(id)?.addEventListener('change', syncAndSearch));
    document.getElementById('btn-sc-flip')?.addEventListener('click', async () => { APP.scoutingFilters.sort_dir = APP.scoutingFilters.sort_dir === 'desc' ? 'asc' : 'desc'; await syncAndSearch(); });
    document.querySelectorAll('[data-sc-sort]').forEach((th) => th.addEventListener('click', async () => {
      const c = th.dataset.scSort; APP.scoutingFilters.sort_dir = APP.scoutingFilters.sort_by === c && APP.scoutingFilters.sort_dir === 'desc' ? 'asc' : 'desc'; APP.scoutingFilters.sort_by = c; await syncAndSearch();
    }));
    document.querySelectorAll('[data-dispatch-scout]').forEach((b) => b.addEventListener('click', async () => {
      try { const res = await api('/api/scouting/dispatch', { method: 'POST', body: JSON.stringify({ player_id: Number(b.dataset.dispatchScout) }) }); APP.state = res.state; toast(res.message); await loadScreenData('scouting'); render(); } catch (e) { toast(e.message, true); }
    }));
    document.getElementById('btn-open-csv')?.addEventListener('click', openCsvImportModal);
  }

  if (APP.screen === 'transfers') {
    document.querySelectorAll('[data-select-neg]').forEach((el) => el.addEventListener('click', () => { APP.activeNeg = APP.negotiations.find((n) => n.id === Number(el.dataset.selectNeg)) || null; render(); }));
    const submitCounter = async (overridePayload = null) => {
      if (!APP.activeNeg) return;
      const payload = overridePayload || {};
      if (!overridePayload) {
        if (APP.activeNeg.stage === 'club') {
          payload.fee = Number(document.getElementById('neg-fee')?.value || 0);
          if (APP.activeNeg.direction === 'buy') {
            payload.installments = Number(document.getElementById('neg-inst')?.value || 0);
            payload.sell_on_pct = Number(document.getElementById('neg-sellon')?.value || 0);
          }
        } else if (APP.activeNeg.stage === 'agent') {
          payload.wage_offer = Number(document.getElementById('neg-wage')?.value || 5000);
          payload.agent_fee = Number(document.getElementById('neg-agent')?.value || 25000);
          payload.contract_years = Number(document.getElementById('neg-years')?.value || 3);
          payload.signing_bonus = Number(document.getElementById('neg-sbonus')?.value || 0);
          payload.goal_bonus = Number(document.getElementById('neg-gbonus')?.value || 0);
          payload.appearance_bonus = Number(document.getElementById('neg-abonus')?.value || 0);
          payload.perks = [...document.querySelectorAll('.neg-perk:checked')].map((el) => el.value);
        }
      }
      try {
        const res = await api(`/api/negotiations/${APP.activeNeg.id}/counter`, { method: 'POST', body: JSON.stringify(payload) });
        APP.state = res.state; APP.activeNeg = res.negotiation;
        APP.negotiations = (await api('/api/negotiations')).negotiations; render();
      } catch (e) { toast(e.message, true); }
    };
    document.getElementById('btn-fill-fee')?.addEventListener('click', () => { const el = document.getElementById('neg-fee'); if (el && APP.activeNeg) { el.value = APP.activeNeg.target_fee; toast(`Filled asking price: ${fmtMoney(APP.activeNeg.target_fee)}`); } });
    document.getElementById('btn-accept-fee')?.addEventListener('click', () => { if (APP.activeNeg) submitCounter({ fee: APP.activeNeg.target_fee, installments: 0, sell_on_pct: Number(document.getElementById('neg-sellon')?.value || 0) }); });
    document.getElementById('btn-fill-wage')?.addEventListener('click', () => { const el = document.getElementById('neg-wage'); if (el && APP.activeNeg) { el.value = APP.activeNeg.target_wage; toast(`Filled demanded wage: ${fmtMoney(APP.activeNeg.target_wage)}/wk`); } });
    document.getElementById('btn-accept-wage')?.addEventListener('click', () => {
      if (!APP.activeNeg) return;
      submitCounter({
        wage_offer: APP.activeNeg.target_wage, agent_fee: Number(document.getElementById('neg-agent')?.value || APP.activeNeg.agent_fee),
        contract_years: Number(document.getElementById('neg-years')?.value || 3),
        signing_bonus: Number(document.getElementById('neg-sbonus')?.value || 0),
        goal_bonus: Number(document.getElementById('neg-gbonus')?.value || 0),
        appearance_bonus: Number(document.getElementById('neg-abonus')?.value || 0),
        perks: [...document.querySelectorAll('.neg-perk:checked')].map((el) => el.value),
      });
    });
    document.getElementById('btn-neg-counter')?.addEventListener('click', () => submitCounter());
    document.getElementById('btn-neg-accept-sell')?.addEventListener('click', () => { if (APP.activeNeg) submitCounter({ fee: APP.activeNeg.current_fee }); });
    document.getElementById('btn-neg-walk')?.addEventListener('click', async () => {
      if (!APP.activeNeg) return;
      APP.state = (await api(`/api/negotiations/${APP.activeNeg.id}/walkaway`, { method: 'POST' })).state;
      await loadScreenData('transfers'); render(); toast('Negotiation ended.');
    });
  }

  if (APP.screen === 'interviews') {
    document.querySelectorAll('[data-iv-opt]').forEach((b) => b.addEventListener('click', async () => {
      const res = await api(`/api/interviews/${b.dataset.ivId}/answer`, { method: 'POST', body: JSON.stringify({ option_id: b.dataset.ivOpt }) });
      APP.state = res.state; await loadScreenData('interviews'); render(); toast(`Press: ${res.impact_summary}`);
    }));
    document.querySelectorAll('[data-iv-custom]').forEach((b) => b.addEventListener('click', async () => {
      const id = b.dataset.ivCustom, txt = document.getElementById(`iv-custom-${id}`)?.value || '';
      if (!txt.trim()) { toast('Type an answer first!', true); return; }
      const res = await api(`/api/interviews/${id}/answer`, { method: 'POST', body: JSON.stringify({ custom_text: txt }) });
      APP.state = res.state; await loadScreenData('interviews'); render(); toast(`AI Press: ${res.impact_summary}`);
    }));
  }

  if (APP.screen === 'datahub' && APP.dataHub) {
    const sc = document.getElementById('shotmap-canvas');
    if (sc) renderShotMap(sc, APP.dataHub.shots || []);
    document.getElementById('radar-player-sel')?.addEventListener('change', (e) => { APP.selectedRadarIdx = Number(e.target.value); render(); });
  }
}

boot();
