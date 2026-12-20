# nflverse Documentation

Reference for **`nflverse`** — the open-source NFL data ecosystem (`nflverse/nfldata` and
`nflverse/nflverse-data` GitHub releases). Free, keyless, community-maintained, and
published as CSV downloads that the engine decodes into ordinary JSON row arrays. Probed
live 2026-12-20.

## Why this provider is here

Other providers in this catalogue handle live NFL scoreboards (`espn`) and managed fantasy
leagues (`sleeper`, `espnfantasy`). None of them carries **25+ seasons of NFL closing
spreads, totals, moneylines, rest days, weather, and starting QBs** in a single
backtestable table, nor the **cross-platform team and player ID crosswalks** that link
GSIS, ESPN, Sleeper, Yahoo, Pro Football Reference, PFF, Sportradar, and DraftKings
records together. `nflverse` supplies both — making it the foundational historical and
reference layer for NFL modelling, CLV evaluation, and cross-provider joins.

## Authentication and hosts

**No API key, token, or cookie is required.** Requests go directly to two public GitHub
origins declared in `base_urls`:

- `nfldata` — `https://raw.githubusercontent.com/nflverse/nfldata/master/data`
  (`teams.csv`, `games.csv`).
- `releases` — `https://github.com/nflverse/nflverse-data/releases/download`
  (`trades`, `combine`, `draft_picks`, `rosters`, `injuries`, `depth_charts`). GitHub
  responds with a `302` redirect to `objects.githubusercontent.com`, which the HTTP client
  follows automatically.

Default headers send an honest `User-Agent` and `Accept: text/csv, text/plain, */*`.
Rate limiting defaults to 4 requests/second with 2 retries on `429`/`5xx` and a 30-second
read timeout.

## Tools

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `nflverse_teams` | `nflverse.reference` | `ref.teams` | NFL team metadata and cross-provider ID crosswalk per season from 2002 (~800 rows, ~91 KB) |
| `nflverse_combine` | `nflverse.reference` | `ref.players`, `stats.player_profile` | NFL Scouting Combine height, weight, 40-yard dash, bench, jumps, cone, and shuttle since 2000 (~8,968 rows, ~894 KB) |
| `nflverse_draft_picks` | `nflverse.reference` | `sport.draft`, `stats.player_career` | NFL Draft picks since 1980 with college, PFR Approximate Value (`w_av`, `car_av`, `dr_av`), honours, and career totals (~12,927 rows, ~1.66 MB) |
| `nflverse_trades` | `nflverse.rosters` | `sport.transactions` | NFL player and draft-pick trade ledger since 2002, one row per asset leg grouped by `trade_id` (~4,975 rows, ~287 KB) |
| `nflverse_injuries` | `nflverse.rosters` | `sport.injuries` | Weekly official NFL injury reports and practice participation for one `{season}` (~6,263 rows, ~817 KB for 2024) |
| `nflverse_rosters` | `nflverse.rosters` | `ref.players` | League-wide NFL seasonal rosters for one `{season}` with bio, draft info, and 10+ platform player IDs (~3,140 rows, ~1.0 MB for 2025) |
| `nflverse_depth_charts` | `nflverse.rosters` | `sport.depth_chart` | Weekly NFL team depth charts for one `{season}` by formation and `depth_team` rank (~37,779 rows, ~3.4 MB for 2024) |
| `nflverse_games` | `nflverse.games` | `sport.match_score`, `stats.closing_odds` | Every NFL regular-season and playoff game since 1999 with scores, closing lines, rest, weather, QBs, coaches, and referee (~7,548 rows, ~2.2 MB) |

`nflverse_teams` sits first in `nflverse.reference` (~91 KB) and `nflverse_trades` sits
first in `nflverse.rosters` (~287 KB) so `sportsdata-mcp doctor` probes fast,
schedule-independent files on both `nfldata` and `releases`.

## ID model and typical workflow

Three canonical keys unify the nflverse ecosystem and connect cleanly to sibling providers:

1. **`game_id` (`YYYY_WW_AWAY_HOME`)** — e.g. `1999_01_MIN_ATL` or `2024_18_DET_MIN`.
   Returned by `nflverse_games` alongside external game keys (`old_game_id`, `gsis`,
   `pfr`, `pff`, `espn`, `ftn`). Matches `nfelo_games.game_id` **verbatim** for 1:1 joins
   between market closing lines, actual box-score results, and nfelo Elo projections.
2. **Team abbreviation (`team` / `club_code`)** — 2–3 letter franchise codes (`ARI`, `GB`,
   `KC`, `LA`, `LV`, `LAC`). Call `nflverse_teams` first whenever joining across eras or
   external feeds: it tracks historical franchise relocations (`STL` → `LA`, `SD` → `LAC`,
   `OAK` → `LV`) by season and maps each code to `nfl_team_id`, `espn`, `pfr`, `pff`,
   `fo`, `sbr`, and `draft_kings`.
3. **Player IDs (`gsis_id` and `pfr_id`)** — `nflverse_rosters` is the master player
   crosswalk: every row carries `gsis_id` (NFL's `00-00xxxxx` identifier used by
   `nflverse_injuries`, `nflverse_depth_charts`, and `nflverse_games` QB columns) alongside
   `espn_id`, `sleeper_id`, `yahoo_id`, `pfr_id`, `pff_id`, `sportradar_id`, `rotowire_id`,
   and `fantasy_data_id`. Use `pfr_id` (e.g. `RivePh00`) to join into `nflverse_combine`,
   `nflverse_trades`, and `nflverse_draft_picks` (`pfr_player_id`).

## Season availability

Not every seasonal file covers the same year span:

- **`nflverse_rosters`** (`roster_{season}.csv`): 1920 onward; rich multi-platform ID
  crosswalks are populated from 1999 onward. `2025` is verified complete (~3,140 rows).
- **`nflverse_injuries`** (`injuries_{season}.csv`): **2009 through 2024**. The NFL
  retired the legacy machine-readable weekly injury endpoint after the 2024 season, so
  `2024` is the latest complete seasonal file published in this CSV release; requesting
  `2025` or newer returns HTTP 404.
- **`nflverse_depth_charts`** (`depth_charts_{season}.csv`): 2001 onward. `2024` is
  complete in the classic weekly schema documented here (~37,779 rows).
- **Single-file archives** (`nflverse_teams`, `nflverse_games`, `nflverse_trades`,
  `nflverse_combine`, `nflverse_draft_picks`): cumulative multi-decade tables updated in
  place — no season parameter required.

## Quirks, units, and gotchas

| Symptom or trap | Cause and how to handle it |
|---|---|
| **Inverted ATS spreads** | **`nflverse_games.spread_line` is POSITIVE when the HOME team is favoured**, matching `result = home_score - away_score` (e.g. `1999_01_MIN_ATL` has `spread_line = -4` because away MIN was favoured by 4). Standard sportsbooks and `nfelo` use the **opposite** sign (home favourite negative). Always negate `spread_line` before comparing against sportsbook or `nfelo` spreads! |
| **Everything is a string** | Every endpoint uses `response_format: csv`. Numbers (`away_score`, `spread_line`, `forty`, `height`, `week`) and booleans (`hof`: `"TRUE"`/`"FALSE"`, `overtime`: `"0"`/`"1"`) arrive as strings. Cast before numeric comparison or sorting. |
| **Missing values are `""`** | Blank CSV cells decode as empty strings (`""`), not `null` — e.g. `temp`/`wind` for dome games, `away_moneyline` in pre-2006 games, or untested Combine drills. Guard casts against `""`. |
| **Team column name differs** | `nflverse_depth_charts` uses **`club_code`** rather than `team`. `nflverse_trades` uses `gave` and `received`. |
| **Height units differ across tables** | `nflverse_rosters.height` is total inches (`"77"` = 6'5"), whereas `nflverse_combine.ht` is hyphenated feet-inches (`"6-4"`). |
| **Multi-row trades** | `nflverse_trades` emits one row per asset moved, not one row per deal. Group by `trade_id` to reconstruct the full trade; player legs populate `pfr_id`/`pfr_name` while pick legs populate `pick_season`/`pick_round`/`pick_number`. |
| **Payload sizes** | Cumulative archives (`games.csv` ~2.2 MB, `draft_picks.csv` ~1.66 MB) and `depth_charts_{season}.csv` (~3.4 MB) are large CSVs. If you configure `SPORTSDATA_MCP_MAX_BYTES` to a small cap, raise `providers.nflverse.max_response_bytes` accordingly. |

## Cross-provider comparison

- **`stats.closing_odds`** — joins `footballdatauk` (European soccer closing odds) and
  `nfelo` (NFL Elo + market lines) as a backtestable historical odds feed. Join
  `nflverse_games` with `nfelo_games` on `game_id` to pair nflverse's full game metadata
  (scores, weather, rest, moneylines, starting QBs, referee) with nfelo's pre-game Elo
  ratings and cover probabilities — remembering to negate `nflverse_games.spread_line`.
- **`ref.players` / `ref.teams`** — use `nflverse_rosters` and `nflverse_teams` to
  translate player and team identifiers into `sleeper`, `espn`, and `espnfantasy` without
  fuzzy name matching.
- **`sport.injuries` / `sport.depth_chart` / `sport.transactions` / `sport.draft`** —
  provides deep historical NFL coverage (back to 1980–2009 depending on table) alongside
  current-season league feeds.

## Not modelled

- **Next Gen Stats (`ngs_{season}_passing.csv`, etc.)** — `nextgen_stats/ngs_2025_passing.csv`
  returned HTTP 404 on live probe (2026-12-20) and is deliberately excluded.
- **Play-by-play (`play_by_play_{season}.csv`)** — individual season CSVs exceed 40–60 MB
  raw (hundreds of columns per play), far outside interactive MCP tool context budgets.
