# StatsBomb Open Data Documentation

Reference for **`raw.githubusercontent.com/hudl/open-data/master/data`**, the public
Hudl / StatsBomb Open Data repository on GitHub. Free, keyless, no signup, no bot
challenge, and no geo-block. Probed live 2026-12-20.

> **Why this exists alongside league feeds and `americansocceranalysis`.** Official
> league APIs (`premierleague`, `laliga`, `seriea`, `openligadb`) supply fixtures,
> standings and season totals, and [American Soccer Analysis](AmericanSoccerAnalysis.md)
> supplies season-level `xG`, `g+` and `xPass` across North American leagues. StatsBomb
> Open Data is the catalogue's **spatial event-level research archive**: every single
> on-ball pass, shot (with `statsbomb_xg` and shot freeze-frame), carry, pressure,
> tactical shift and — for 360-enabled competitions — camera freeze-frame coordinates of
> every visible player on the pitch.

## Contents

- [Auth, transport, and licensing](#auth-transport-and-licensing)
- [The ID model and workflow](#the-id-model-and-workflow)
- [Tools](#tools)
- [Pitch coordinates and event anatomy](#pitch-coordinates-and-event-anatomy)
- [Payload sizes and 360 coverage](#payload-sizes-and-360-coverage)
- [Quirks, units, and gotchas](#quirks-units-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)

## Auth, transport, and licensing

Authentication is `type: none`. All five endpoints fetch static JSON documents directly
from `https://raw.githubusercontent.com/hudl/open-data/master/data` with a polite
`User-Agent`, `Accept: application/json, text/plain`, a `5` rps token bucket, `30s`
timeout, and retries on `429` / `5xx`.

Because GitHub's raw CDN serves JSON files with `Content-Type: text/plain; charset=utf-8`,
the engine's defensive JSON decoder explicitly accepts valid JSON payloads carrying a
`text/plain` content type. There is **no query engine, filtering, or pagination** on the
server — each URL returns the entire static file.

> **Attribution.** Hudl / StatsBomb publishes Open Data for non-commercial research,
> education and personal projects under the repository's public licence (attribution to
> StatsBomb / Hudl required; commercial redistribution is prohibited). Check the
> upstream `LICENSE.pdf` in `hudl/open-data` before publishing outputs.

## The ID model and workflow

Every lookup walks a three-level integer hierarchy:

```text
statsbomb_competitions()                             -> (competition_id, season_id)  [80 rows, ~35 KB]
       │   e.g. (43, 106) = 2022 FIFA World Cup
       │        (9, 281)  = 2023/2024 1. Bundesliga
       ▼
statsbomb_matches(competition_id, season_id)         -> match_id                     [~119 KB for 64 matches]
       │   e.g. 3869685 = 2022 FIFA World Cup Final (Argentina vs France)
       ├── statsbomb_lineups(match_id)               -> both squads, jerseys, cards, positional stints (~28 KB)
       ├── statsbomb_events(match_id)                -> full on-ball event stream with event `id` UUID (~3.76 MB)
       └── statsbomb_three_sixty(match_id)           -> 360 freeze frames joined by `event_uuid` (~9.03 MB)
```

Start with `statsbomb_competitions` to confirm a tournament exists in the open archive,
call `statsbomb_matches` to pick the `match_id`, inspect `statsbomb_lineups` first if
you only need squads/cards/substitutions, and fetch `statsbomb_events` or
`statsbomb_three_sixty` only when you genuinely need event-level or freeze-frame data.

## Tools

| Tool | Group | Capabilities | Returns |
|---|---|---|---|
| `statsbomb_competitions` | `statsbomb.reference` | `sport.competitions_list`, `ref.seasons` | All 80 open competition-seasons: `competition_id`, `season_id`, `country_name`, `competition_name`, `competition_gender`, `season_name`, `match_available`, `match_available_360` (~35 KB) |
| `statsbomb_matches` | `statsbomb.reference` | `sport.fixtures_by_date`, `sport.match_score`, `sport.match_detail` | Every match in a competition-season: `match_id`, `match_date`, `kick_off`, `home_team`, `away_team` (with `managers`), `home_score`, `away_score`, `match_week`, `competition_stage`, `stadium`, `referee`, `match_status_360` (~119 KB for World Cup) |
| `statsbomb_lineups` | `statsbomb.match` | `sport.lineups` | Both teams' matchday squads: `team_id`, `team_name`, `lineup[]` with `player_id`, `player_name`, `jersey_number`, `country`, `cards[]`, and timed `positions[]` stints (~28 KB) |
| `statsbomb_events` | `statsbomb.match` | `stats.play_by_play`, `stats.shot_chart`, `stats.advanced_metrics` | Full match on-ball event stream (~3,000–4,500 events, **~2–4 MB**): `id`, `index`, `period`, `timestamp`, `minute`, `second`, `type`, `possession`, `team`, `player`, `location`, `tactics`, `pass`, `shot` (`statsbomb_xg`, `freeze_frame`), `carry`, `duel`, `pressure` |
| `statsbomb_three_sixty` | `statsbomb.match` | `stats.advanced_metrics` | StatsBomb 360 camera tracking per event (**~5–10 MB**): `event_uuid`, `visible_area` polygon, and `freeze_frame[]` (`teammate`, `actor`, `keeper`, `location`) — only for 360-enabled matches |

## Pitch coordinates and event anatomy

StatsBomb standardises every pitch to **120 × 80 yards**, always oriented so the acting
team attacks **left to right**:

- `[0, 0]` — top-left corner (defending team's left corner flag)
- `[60, 40]` — center spot
- `[120, 40]` — center of the attacking goal line (goalposts sit at `[120, 36]` and `[120, 44]`)
- Penalty area spans `x = 102..120`, `y = 18..62`; penalty spot is `[108, 40]`.

Events in `statsbomb_events` are polymorphic JSON objects sharing a common envelope
(`id`, `index`, `period`, `timestamp`, `minute`, `second`, `type.name`, `possession`,
`team`, `player`, `location`) plus a nested sub-object named after the action (`pass`,
`shot`, `carry`, `dribble`, `duel`, `goalkeeper`, `tactics`). For example, `type.name ==
"Starting XI"` carries `tactics: {formation, lineup}` while `type.name == "Shot"` carries
`shot: {statsbomb_xg, end_location, outcome, body_part, technique, freeze_frame}`.

## Payload sizes and 360 coverage

Measured live on the 2022 FIFA World Cup Final (`competition_id=43`, `season_id=106`,
`match_id=3869685` — a 120-minute match plus penalties):

- `statsbomb_competitions` → **34.9 KB** (80 competition-seasons)
- `statsbomb_matches(43, 106)` → **119.1 KB** (64 matches)
- `statsbomb_lineups(3869685)` → **28.4 KB** (2 team objects)
- `statsbomb_events(3869685)` → **3.76 MB** (4,407 events) — **LARGE**
- `statsbomb_three_sixty(3869685)` → **9.03 MB** (3,683 freeze frames) — **VERY LARGE**

Because `statsbomb_events` and `statsbomb_three_sixty` are multi-megabyte raw arrays,
avoid calling them speculatively in small context windows or when `SPORTSDATA_MCP_MAX_BYTES`
is set tightly. Always inspect `statsbomb_lineups` first when squad or card details
suffice.

## Quirks, units, and gotchas

| Symptom or trap | Cause and fix |
|---|---|
| **HTTP 404 on `statsbomb_three_sixty`** | Most historical open-data matches do **not** include 360 tracking. Verify `match_available_360` is non-null in `statsbomb_competitions` (and `match_status_360 == "available"` in `statsbomb_matches`) before calling `statsbomb_three_sixty`. |
| **No player names or IDs in `statsbomb_three_sixty`** | 360 `freeze_frame[]` entries carry only `{teammate, actor, keeper, location}` booleans and coordinates — player identities are intentionally absent. Join `event_uuid` to `id` in `statsbomb_events` to identify the acting player (`actor: true`). |
| **Historical archive, not live scores** | StatsBomb Open Data is a curated research release (World Cups, Euros, Bayer Leverkusen's 2023/24 Bundesliga, Messi's La Liga archive, WSL, NWSL snapshots, etc.), not a live fixture feed. Check `statsbomb_competitions` first rather than assuming a current season exists. |
| **Raw GitHub serves `text/plain`** | `raw.githubusercontent.com` responds with `Content-Type: text/plain; charset=utf-8`; this is normal and decoded automatically as JSON. |
| **Penalty shootout events have `period: 5`** | Regulation halves are periods `1` and `2`, extra-time halves are `3` and `4`, and penalty shootouts are `5`. Filter `period != 5` when computing open-play or non-shootout xG totals. |
| **`visible_area` is a flat coordinate list** | On `statsbomb_three_sixty`, `visible_area` is a flat list `[x1, y1, x2, y2, ...]` of alternating x/y polygon vertices (and can be `null` on some frames), not an array of `[x, y]` pairs. |

## Cross-provider comparison

- `stats.play_by_play` / `stats.shot_chart` → StatsBomb is the catalogue's deepest
  keyless **soccer** spatial event feed (every pass, shot xG, carry, pressure and 360
  freeze frame), complementing `nhl`, `mlb` and `espn` play-by-play in other sports.
- `stats.advanced_metrics` → Pair with [American Soccer Analysis](AmericanSoccerAnalysis.md)
  for current multi-season North American `xG`, `g+` and `xPass` aggregates, and with
  [Football-Data.co.uk](FootballDataUK.md) for historical European closing odds.
- `sport.lineups` → `statsbomb_lineups` goes deeper than standard match lineups by
  recording exact timestamped `positions[]` intervals across substitutions and tactical
  shifts (`start_reason` / `end_reason`). StatsBomb `player_id` and `team_id` integers
  are StatsBomb-specific and do not match Opta, ESPN, or ASA IDs; join across providers
  by name and match date.
