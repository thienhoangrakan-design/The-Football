# The Football — Desktop Football Management Simulation

A Python-powered Football Manager desktop clone blending **FM12** depth (Role/Duty, Touchline Shouts, Agent negotiations, Team Talks, Board Confidence) with **Modern FM** analytics (**xG**, **Data Hub** shot maps & radars, Tactical Presets like *Gegenpress* and *Tiki-Taka*), a real-time **2D Canvas Match Engine**, **U15 & U18 Academies**, and a 3-layer modular SQLite database (Procedural + CSV/JSON Real Import + optional **Blue Lock / Ao Ashi / Captain Tsubasa** Season 1 Pack).

## Quick Start

```powershell
python run_desktop.py
```

Or run server-only mode (for browser preview):

```powershell
python run_desktop.py --web
```

## Run Tests

```powershell
pytest
```

## Project Structure

- `backend/db/` — SQLite schema, connection & save-game manager
- `backend/generators/` — Top 5 European nations procedural world generator, U15/U18 youth intakes, Anime/Manga Pack loader
- `backend/importers/` — CSV/JSON real-world dataset importer & validator
- `backend/engine/` — 2D Match Engine (tick physics, tactical AI, Role/Duty modifiers, xG model, Instant Result)
- `backend/world/` — Fixture scheduling (Leagues, Domestic Cups, Champions/Europa Cups), Calendar Continue loop, Season rollover, U15/U18 development & promotions
- `backend/systems/` — Transfers, Agent negotiations, Finances, Scouting, Training, Morale/Team Talks
- `backend/api/` — Starlette REST + WebSocket API server
- `frontend/` — Modular FM Dark UI + 60 FPS HTML5 Canvas 2D pitch viewer + Data Hub SVG visualizations
- `data/packs/` — Modular JSON packs (`anime_pack.json` featuring Blue Lock, Ao Ashi, Captain Tsubasa)
- `data/templates/` — CSV/JSON templates for importing real-world databases
