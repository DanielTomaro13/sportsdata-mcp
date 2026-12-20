# MoneyPuck Documentation

Reference for **`moneypuck.com/moneypuck/playerData/seasonSummary`** — public NHL expected
goals (xG), shot-attempt possession (Corsi/Fenwick), goalie danger-zone performance, Game
Score, and line-combination analytics, published as per-season CSV downloads and decoded
automatically into JSON arrays by the engine. Free, keyless, no signup, no geo-block.
Probed live 2026-12-20.

> **Why this exists alongside `nhl`.** The [NHL API provider](NHL.md) (`api-web.nhle.com`)
> covers schedules, live scores, box scores, rosters, standings, and traditional point/save
> leaders. MoneyPuck is the **public NHL analytics layer** alongside it: flurry- and
> score/venue-adjusted expected goals (`xGoalsFor`, `xGoalsAgainst`, `xGoalsPercentage`),
> Corsi and Fenwick share, goalie Goals Saved Above Expected (`xGoals - goals`) broken down
> by low/medium/high danger shots, skater Game Score and on-ice/off-ice differentials, and
> forward-line / defense-pair ratings across game states.

## Contents

- [Auth, headers, and CSV decoding](#auth-headers-and-csv-decoding)
- [ID model, season format, and workflow](#id-model-season-format-and-workflow)
- [Tools](#tools)
- [Payload sizes and context budget](#payload-sizes-and-context-budget)
- [Reading MoneyPuck columns](#reading-moneypuck-columns)
- [Quirks and gotchas](#quirks-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)

## Auth, headers, and CSV decoding

- **Authentication:** None (`auth.default.type: none`, `requires_user_key: false`).
- **Base URL:** `https://moneypuck.com/moneypuck/playerData/seasonSummary`
- **Headers:** Standard identifying `User-Agent` and `Accept: text/csv, */*`.
- **Rate limit:** Default `2` req/s with retries on `429` and `5xx`.

Every endpoint declares `response_format: csv`. The engine checks HTTP status and any
configured response-size cap first, parses the CSV with `csv.DictReader`, drops trailing blank
lines, and hands ordinary JSON row objects to the caller. Because the upstream wire format is
CSV, **every field value arrives as a string** — cast to `float` or `int` before computing
rates, diffs, or rankings.

## ID model, season format, and workflow

MoneyPuck serves static path-addressed season summaries (`/{season}/{game_type}/<entity>.csv`)
with no query parameters and no discovery step required:

```
1. Pick season (4-digit START year: 2025 = 2025-26, 2024 = 2024-25) and game_type (regular | playoffs):
   moneypuck_teams(season=2025, game_type="regular")     → 160 rows (~100 KB)
   moneypuck_goalies(season=2025, game_type="regular")   → ~490 rows (~93 KB)
   moneypuck_skaters(season=2025, game_type="regular")   → ~4,700 rows (LARGE ~3.4 MB)
   moneypuck_lines(season=2025, game_type="regular")     → ~3,000 rows (LARGE ~1.6 MB)

2. Filter on `situation` FIRST (`"5on5"`, `"all"`, `"5on4"`, `"4on5"`, or `"other"`):
   Each team, goalie, skater, and line appears once per game state.

3. Join directly to the `nhl` provider:
   goalie/skater row["playerId"] ──▶ nhl_player(playerId=int(row["playerId"]))
   team row["team"]              ──▶ 3-letter club code used by nhl_roster / nhl_club_schedule
```

On `moneypuck_lines`, `lineId` is the literal string concatenation of the players' 7-digit NHL
player IDs (for example, `"847798784816248484144"` = `8477987` + `8481624` + `8484144` for
`Donato-Bedard-Mikheyev`). Keep `lineId` as a string — converting a 21-digit string to a
64-bit float silently corrupts the trailing digits.

## Tools

All four tools live in the single **`moneypuck.nhl`** group.

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `moneypuck_teams` | `moneypuck.nhl` | `stats.advanced_metrics`, `stats.team_season` | All 32 NHL teams × 5 situations (~100 KB, 160 rows): `xGoalsPercentage`, `corsiPercentage`, `fenwickPercentage`, flurry/score-venue-adjusted xG, shots, and goals for/against |
| `moneypuck_goalies` | `moneypuck.nhl` | `stats.advanced_metrics`, `stats.player_season`, `stats.leaders_season` | All NHL goalies × 5 situations (~93 KB, ~490 rows): `xGoals`, `goals`, unblocked shot attempts, low/medium/high-danger shots and xG, rebounds vs `xRebounds`, freezes vs `xFreeze` |
| `moneypuck_skaters` | `moneypuck.nhl` | `stats.advanced_metrics`, `stats.player_season`, `stats.leaders_season` | **LARGE (~3.4 MB, ~4,700 rows):** All NHL skaters × 5 situations: `gameScore`, `onIce_*` / `offIce_*` xG%, Corsi%, Fenwick%, `iceTimeRank`, and individual `I_F_*` expected goals and shooting stats |
| `moneypuck_lines` | `moneypuck.nhl` | `stats.advanced_metrics`, `stats.team_season` | **LARGE (~1.6 MB, ~3,000 rows):** Forward lines (`position="line"`) and defensive pairings (`position="pairing"`) × situations: `lineId`, hyphenated `name`, `icetime`, `xGoalsPercentage`, `corsiPercentage`, `fenwickPercentage`, and for/against shot/goal counts |

## Payload sizes and context budget

- **`moneypuck_teams` (~100 KB)** and **`moneypuck_goalies` (~93 KB)** are compact and safe for
  routine interactive queries and automated health checks.
- **`moneypuck_skaters` (~3.4 MB)** and **`moneypuck_lines` (~1.6 MB)** ship the entire regular
  season in one CSV with 100+ columns per row. Use them deliberately (prefer `game_type="playoffs"`
  when inspecting postseason runs, which is far smaller). If your client configures a strict
  `SPORTSDATA_MCP_MAX_BYTES` cap below 3.5 MB, `moneypuck_skaters` and `moneypuck_lines` will
  return `RESPONSE_TOO_LARGE` unless `providers.moneypuck.max_response_bytes` is raised or set
  to `0` (uncapped).

## Reading MoneyPuck columns

- **Situations (`situation`):** `all` (all strengths combined), `5on5` (even strength 5-on-5),
  `5on4` (power play), `4on5` (penalty kill), `other` (4-on-4, 3-on-3 OT, 6-on-5 empty net,
  5-on-3, etc.).
- **Units:**
  - `xGoalsPercentage`, `corsiPercentage`, `fenwickPercentage`, `onIce_xGoalsPercentage`, and
    `offIce_xGoalsPercentage` are **0–1 decimals** (`"0.54"` = 54%), NOT 0–100 percentages.
  - `iceTime` / `icetime` is in **seconds** (e.g. `"9317.0"` = 155.3 minutes), NOT `MM:SS`.
  - Goalie **Goals Saved Above Expected (GSAx)** is `float(xGoals) - float(goals)` (positive
    means the goalie saved more goals than an average goalie facing the same shots).
- **Skater column prefixes (`moneypuck_skaters`):**
  - `I_F_*` — **Individual For** (shots, `I_F_xGoals`, `I_F_goals`, rebounds, etc. generated by
    the skater themselves).
  - `OnIce_F_*` / `OnIce_A_*` — Team totals For / Against while this skater is on the ice.
  - `OffIce_F_*` / `OffIce_A_*` — Team totals For / Against while this skater is on the bench.

## Quirks and gotchas

| Symptom | Cause and workaround |
|---|---|
| **5× duplicate teams or players in results** | Every entity has up to five rows — one per `situation` (`all`, `5on5`, `5on4`, `4on5`, `other`). Always filter on `situation` first. |
| **`KeyError: 'icetime'` on `moneypuck_teams` (or `'iceTime'` on players)** | MoneyPuck uses camelCase **`iceTime`** in `teams.csv` and lowercase **`icetime`** in `goalies.csv`, `skaters.csv`, and `lines.csv`. |
| **Duplicate `team` header in `teams.csv`** | Columns 0 and 3 of `teams.csv` are both named `team` (holding the same 3-letter abbreviation). Python's `csv.DictReader` collapses them cleanly into a single `team` key. |
| **HTTP 404 when passing NHL season id `20252026`** | MoneyPuck uses the **4-digit season start year** (`2025` for 2025-26), unlike `nhl` which uses 8-digit concatenated years (`20252026`). |
| **`RESPONSE_TOO_LARGE` on skaters or lines** | `moneypuck_skaters` (~3.4 MB) and `moneypuck_lines` (~1.6 MB) are large full-season CSVs. Check `SPORTSDATA_MCP_MAX_BYTES` or override `providers.moneypuck.max_response_bytes: 0`. |
| **Corrupted `lineId` digits after numeric cast** | `lineId` concatenates two or three 7-digit NHL player IDs (14–21 digits), exceeding IEEE-754 float64 precision. Always keep `lineId` as a string. |
| **Wrong sort order (`"9.5" > "12.1"`)** | All CSV values arrive as strings. Cast to `float`/`int` before sorting or arithmetic. |

## Cross-provider comparison

- **`nhl` (`api-web.nhle.com`):** Natural companion provider. `playerId` on `moneypuck_goalies`
  and `moneypuck_skaters` matches `nhl_player`, `nhl_roster`, and `nhl_boxscore` verbatim, and
  team codes match `nhl_standings` and `nhl_club_schedule` (just translate `season=2025` ↔
  `"20252026"`). Use `nhl` for live games, schedules, rosters, and standings; use `moneypuck`
  for expected goals, possession shares, GSAx, and line-level analytics.
- **`espn` (`hockey/nhl`) and bookmakers (`pinnacle`, `fanduel`, `betfair`, `kalshi`):**
  Pair 5-on-5 team `xGoalsPercentage` from `moneypuck_teams` and goalie GSAx from
  `moneypuck_goalies` against live NHL moneyline and totals markets.
- **`stats.advanced_metrics`:** Joins `baseballsavant` (MLB Statcast) and `datagolf` (strokes
  gained) under the same advanced-analytics capability tag across sports.
