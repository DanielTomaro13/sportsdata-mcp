# American Soccer Analysis API Documentation

Reference for **`app.americansocceranalysis.com/api/v1`**, the public REST API backing
American Soccer Analysis's Expected Goals (`xG`), Expected Assists (`xA`), Goals Added
(`g+`) and Expected Passing (`xPass`) models across six North American soccer leagues.
No API key, no signup, no bot challenge, and no geo-block. Probed live 2026-12-20.

> **Why this exists alongside `espn` and `statsbomb`.** The [ESPN provider](ESPN.md)
> already serves basic MLS and NWSL schedules and scores, while
> [StatsBomb Open Data](StatsBomb.md) is a frozen historical archive of selected
> international and European tournaments. American Soccer Analysis is the live,
> multi-season **advanced analytics** layer for North American soccer — the only keyless
> feed in the catalogue that calculates team `xPoints`, goalkeeper post-shot `xG` faced,
> six-action possession value (`g+`), and pass difficulty (`xPass`) across MLS, NWSL and
> the USL pyramid.

## Contents

- [Auth, headers, and leagues](#auth-headers-and-leagues)
- [The ID model and workflow](#the-id-model-and-workflow)
- [Tools](#tools)
- [Understanding ASA's analytics models](#understanding-asas-analytics-models)
- [Quirks, units, and gotchas](#quirks-units-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)

## Auth, headers, and leagues

Authentication is `type: none` — every endpoint is completely public and keyless. The
provider sends a standard identifying `User-Agent` and `Accept: application/json`,
throttled to `3` requests per second with a `30s` timeout and retries on `429` / `5xx`.

Every endpoint takes a required `{league}` path segment from the six supported leagues:

| Slug | Competition |
|---|---|
| `mls` | Major League Soccer (men's D1) |
| `nwsl` | National Women's Soccer League (women's D1) |
| `uslc` | USL Championship (men's D2) |
| `usl1` | USL League One (men's D3) |
| `mlsnp` | MLS Next Pro (men's D3) |
| `usls` | USL Super League (women's D1) |

## The ID model and workflow

ASA's match and analytics endpoints return **opaque 10-character alphanumeric hash IDs**
(`team_id`, `player_id`, `stadium_id`, `manager_id`, `referee_id`, `game_id`) with **no
human-readable names embedded**. Joining reference tables to analytics tables is always
a two-step workflow:

```text
americansocceranalysis_teams(league)          -> team_id        (e.g. "0KPqjA456v" = San Jose Earthquakes)
americansocceranalysis_players(league, ...)   -> player_id      (e.g. "0Oq624oPq6")
americansocceranalysis_stadia(league)         -> stadium_id     (e.g. "0x5gJZjM7O")
americansocceranalysis_managers(league)       -> manager_id     (e.g. "vzqoKeZqap")
americansocceranalysis_referees(league)       -> referee_id     (e.g. "Pk5LRpDQOW")
       │
       ├── americansocceranalysis_games(league, season_name)               -> game_id + entity IDs + scores
       ├── americansocceranalysis_team_xgoals(league, season_name)         -> team xG, xGA, xGD, xPoints
       ├── americansocceranalysis_player_xgoals(league, season_name)       -> player xG, xA, xPlace, Points Added
       ├── americansocceranalysis_goalkeeper_xgoals(league, season_name)   -> GK post-shot xG faced & saves
       ├── americansocceranalysis_team_goals_added(league, season_name)    -> team g+ for/against by action
       ├── americansocceranalysis_player_goals_added(league, season_name)  -> player g+ raw & above average
       └── americansocceranalysis_player_xpass(league, season_name)        -> player xPass & pass distance
```

A typical question ("who were the top five MLS creators by xG + xA in 2025?") calls
`americansocceranalysis_player_xgoals` with `league="mls"` and `season_name="2025"`,
ranks the rows, and resolves only the winning `player_id` hashes through
`americansocceranalysis_players(league="mls", player_id="...")` plus
`americansocceranalysis_teams(league="mls")`.

## Tools

| Tool | Group | Capabilities | Returns |
|---|---|---|---|
| `americansocceranalysis_teams` | `americansocceranalysis.reference` | `ref.teams` | Club catalogue: `team_id`, `team_name`, `team_short_name`, `team_abbreviation` (~3.4 KB for MLS) |
| `americansocceranalysis_players` | `americansocceranalysis.reference` | `ref.players` | Player directory: `player_id`, `player_name`, `birth_date`, `height_ft`, `height_in`, `weight_lb`, `nationality`, `primary_broad_position` |
| `americansocceranalysis_stadia` | `americansocceranalysis.reference` | `ref.venues` | Stadium directory: `stadium_id`, `stadium_name`, `capacity`, `year_built`, surface and dimensions |
| `americansocceranalysis_managers` | `americansocceranalysis.reference` | `ref.coaches` | Head coach directory: `manager_id`, `manager_name`, `nationality` |
| `americansocceranalysis_referees` | `americansocceranalysis.reference` | `ref.officials` | Match official directory: `referee_id`, `referee_name`, `birth_date`, `nationality` |
| `americansocceranalysis_games` | `americansocceranalysis.matches` | `sport.fixtures_by_date`, `sport.match_score` | Season fixtures and results with `date_time_utc`, `home_score`, `away_score`, `expanded_minutes`, `matchday`, `knockout_game`, `status` (~233 KB for 2025 MLS) |
| `americansocceranalysis_team_xgoals` | `americansocceranalysis.analytics` | `stats.team_season`, `stats.advanced_metrics` | Team `shots_for`/`against`, `goals_for`/`against`, `xgoals_for`/`against`, `xgoal_difference`, `points`, `xpoints` (~8.5 KB for 2025 MLS) |
| `americansocceranalysis_player_xgoals` | `americansocceranalysis.analytics` | `stats.player_season`, `stats.advanced_metrics` | Outfield `shots`, `shots_on_target`, `goals`, `xgoals`, `xplace`, `goals_minus_xgoals`, `key_passes`, `primary_assists`, `xassists`, `points_added`, `xpoints_added` (~331 KB unfiltered) |
| `americansocceranalysis_goalkeeper_xgoals` | `americansocceranalysis.analytics` | `stats.player_season`, `stats.advanced_metrics` | Goalkeeper `shots_faced`, `goals_conceded`, `saves`, `share_headed_shots`, `xgoals_gk_faced`, `goals_minus_xgoals_gk`, `goals_divided_by_xgoals_gk` (~16 KB) |
| `americansocceranalysis_team_goals_added` | `americansocceranalysis.analytics` | `stats.team_season`, `stats.advanced_metrics` | Team `minutes` plus nested `data[]` with `num_actions_for`/`against` and `goals_added_for`/`against` across six action types (~29 KB) |
| `americansocceranalysis_player_goals_added` | `americansocceranalysis.analytics` | `stats.player_season`, `stats.advanced_metrics` | Player `minutes_played` and `general_position` plus nested `data[]` with `goals_added_raw`, `goals_added_above_avg` and `count_actions` (~571 KB unfiltered) |
| `americansocceranalysis_player_xpass` | `americansocceranalysis.analytics` | `stats.player_season`, `stats.advanced_metrics` | Player `attempted_passes`, `pass_completion_percentage`, `xpass_completion_percentage`, `passes_completed_over_expected`, `_p100`, `avg_distance_yds`, `avg_vertical_distance_yds`, `share_team_touches` (~328 KB unfiltered) |

## Understanding ASA's analytics models

- **Expected Goals (`xgoals`) & Expected Points (`xpoints`).** ASA scores every shot
  based on location, body part, assist type and game state, then simulates each match's
  shot sequence to compute `xpoints`. On `americansocceranalysis_player_xgoals`,
  `xplace` isolates post-shot placement quality (post-shot xG minus pre-shot xG).
- **Goals Added (`g+`).** ASA's on-ball possession-value model assigns every touch a
  change in expected goal difference over the next two possessions, grouped into six
  action buckets inside `data[]`: `Dribbling`, `Fouling`, `Interrupting`, `Passing`,
  `Receiving`, and `Shooting`. On `americansocceranalysis_player_goals_added`, sum
  `goals_added_above_avg` across the six buckets to get a player's total `g+` above the
  positional average for their `general_position`.
- **Expected Passing (`xpass`).** Estimates each pass's completion probability from
  length, angle, origin/destination zone and pressure, yielding
  `passes_completed_over_expected` and the rate-normalised
  `passes_completed_over_expected_p100`.

## Quirks, units, and gotchas

| Symptom or trap | Cause and fix |
|---|---|
| **HTTP 500 on `americansocceranalysis_players`** | **CRITICAL:** `/{league}/players` crashes with `500 - Internal server error` if you send `season_name` or `limit`. Only pass optional `player_id` or `player_name` (or neither). |
| **No team or player names in analytics rows** | Every analytics endpoint returns opaque 10-character hashes (`0KPqjA456v`, `0Oq624oPq6`). Join against `americansocceranalysis_teams` and `americansocceranalysis_players`. |
| **Goalkeeper sign convention looks inverted** | `goals_minus_xgoals_gk` is literally `goals_conceded - xgoals_gk_faced`. **Negative** values (and `goals_divided_by_xgoals_gk < 1.0`) mean better shot-stopping; positive values mean the keeper conceded more than expected. |
| **xPass completion rates look tiny (`0.8235`)** | `pass_completion_percentage` and `xpass_completion_percentage` are **0–1 proportions**, not 0–100 percentages (`0.8235` = 82.35%). By contrast, `passes_completed_over_expected_p100` is scaled per 100 passes. |
| **Distances and heights use imperial units** | `avg_distance_yds` and `avg_vertical_distance_yds` are in **yards**; player bios report `height_ft`, `height_in`, and `weight_lb`. |
| **Nested `data[]` on Goals Added** | `americansocceranalysis_team_goals_added` and `americansocceranalysis_player_goals_added` put the six action types inside a nested `data` array rather than top-level keys. |
| **Large unfiltered player tables (~330–570 KB)** | Full-season `player_xgoals` (~331 KB), `player_xpass` (~328 KB) and `player_goals_added` (~571 KB) return ~800 rows. Pass `minimum_minutes`, `team_id`, or `player_id` whenever you do not need every squad player. |
| **Missing `season_name` returns every year** | Always pass `season_name` (e.g. `"2025"`) on `americansocceranalysis_games` and the six analytics endpoints unless you intentionally want multi-season aggregates. |

## Cross-provider comparison

- `stats.advanced_metrics` → ASA covers live multi-season **North American** soccer
  (`mls`, `nwsl`, `uslc`, `usl1`, `mlsnp`, `usls`), whereas [StatsBomb Open Data](StatsBomb.md)
  provides **event-level** spatial streams and 360 freeze frames for curated historical
  European and international tournaments.
- `sport.match_score` / `sport.fixtures_by_date` → [ESPN](ESPN.md) (`soccer/usa.1`,
  `soccer/usa.nwsl`) gives live in-play MLS/NWSL scoreboards and match summaries;
  `americansocceranalysis_games` gives the exact `game_id` and `expanded_minutes`
  matched to ASA's xG and g+ tables.
- `stats.player_season` / `stats.team_season` → Complements `premierleague`, `laliga`,
  `seriea`, `openligadb` and `fpl` on European football, extending the catalogue's
  keyless soccer analytics depth across North America. ASA entity IDs are ASA-specific
  hashes and do not match ESPN or Opta IDs; join across providers on team/player name
  and match date.
