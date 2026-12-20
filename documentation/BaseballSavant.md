# Baseball Savant / MLB Statcast Documentation

Reference for **`baseballsavant.mlb.com/leaderboard`** — MLB's official Statcast tracking
leaderboards, served as downloadable CSV tables and decoded automatically into JSON arrays
by the engine. Free, keyless, no signup, no geo-block. Probed live 2026-12-20.

> **Why this exists alongside `mlb`.** The [MLB Stats API provider](MLB.md) (`statsapi.mlb.com`)
> covers schedules, box scores, rosters, standings, and traditional box-score leaders. Baseball
> Savant is the **Statcast tracking layer** underneath it: expected batting and pitching metrics
> (`xBA`, `xSLG`, `xwOBA`), exit velocity and barrels, pitch-by-pitch arsenal run values and
> whiff rates, Outs Above Average fielding splits, sprint speed, and 1–100 percentile rankings.
> Both providers share the exact same MLBAM `player_id` / `personId` identifier.

## Contents

- [Auth, headers, and CSV decoding](#auth-headers-and-csv-decoding)
- [ID model and workflow](#id-model-and-workflow)
- [Tools](#tools)
- [Key columns and units](#key-columns-and-units)
- [Quirks and gotchas](#quirks-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)

## Auth, headers, and CSV decoding

- **Authentication:** None (`auth.default.type: none`, `requires_user_key: false`).
- **Base URL:** `https://baseballsavant.mlb.com/leaderboard`
- **Headers:** Standard identifying `User-Agent` and `Accept: text/csv, */*`.
- **Rate limit:** Default `2` req/s with retries on `429` and `5xx`.

Every tool in this provider declares `response_format: csv` and passes `csv=true` by default.
Without `csv=true`, Baseball Savant returns the interactive HTML web page instead of data.
The engine strips Baseball Savant's leading UTF-8 BOM before parsing via `csv.DictReader`, drops
trailing blank lines, and returns a JSON array of row dicts — so callers never handle raw CSV
text. Because the wire format is CSV, **every field value arrives as a string** and must be
cast to `float` or `int` before arithmetic or numerical sorting.

## ID model and workflow

Baseball Savant leaderboards are flat per-season CSV tables — there is no multi-step discovery
walk required before pulling data:

```
1. Pull a season leaderboard directly:
   baseballsavant_expected_stats(type="batter", year=2025, min="q")
   baseballsavant_exit_velo_barrels(type="batter", year=2025, min="q")
   baseballsavant_pitch_arsenal(type="pitcher", year=2025, min="10")
   baseballsavant_outs_above_average(type="Fielder", startYear=2025, endYear=2025, min="q")
   baseballsavant_sprint_speed(year=2025, min="10")
   baseballsavant_percentile_rankings(type="batter", year=2025)

2. Join across Savant tables OR into the `mlb` provider on `player_id`:
   row["player_id"]  ──▶  mlb_player(personId=int(row["player_id"]))
   row["team_id"]    ──▶  mlb_teams(...)   (team_id appears on baseballsavant_sprint_speed)
```

For quick player scouting, start with `baseballsavant_percentile_rankings` (one compact ~44 KB
row per player spanning hitting, bat tracking, speed, and defense), then drill into
`baseballsavant_expected_stats`, `baseballsavant_exit_velo_barrels`, or
`baseballsavant_pitch_arsenal` for the raw underlying measurements.

## Tools

All six tools live in the single **`baseballsavant.statcast`** group.

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `baseballsavant_expected_stats` | `baseballsavant.statcast` | `stats.advanced_metrics`, `stats.player_season`, `stats.leaders_season` | Expected hitting/pitching metrics (`est_ba`, `est_slg`, `est_woba`), actual rates (`ba`, `slg`, `woba`), PA/BIP, and actual-vs-expected diffs (~35 KB) |
| `baseballsavant_exit_velo_barrels` | `baseballsavant.statcast` | `stats.advanced_metrics`, `stats.player_season`, `stats.leaders_season` | Exit velocity (`avg_hit_speed`, `max_hit_speed`, `ev50`, `fbld`, `gb`), launch angle, sweet-spot%, hard-hit% (`ev95percent`), barrels, and hit distances (~30 KB) |
| `baseballsavant_pitch_arsenal` | `baseballsavant.statcast` | `stats.advanced_metrics`, `stats.player_season` | One row per `(player_id, pitch_type)` with `run_value`, `run_value_per_100`, `pitch_usage`, `whiff_percent`, `k_percent`, `put_away`, `hard_hit_percent`, and `est_woba` (~370 KB at `min="10"`) |
| `baseballsavant_outs_above_average` | `baseballsavant.statcast` | `stats.advanced_metrics`, `stats.player_season`, `stats.leaders_season` | Outs Above Average (`outs_above_average`), `fielding_runs_prevented`, directional splits (in-front, behind, 1B/3B line), RHH/LHH splits, and success rates (~23 KB) |
| `baseballsavant_sprint_speed` | `baseballsavant.statcast` | `stats.advanced_metrics`, `stats.player_season`, `stats.leaders_season` | Sprint speed in ft/sec (`sprint_speed`), home-to-first time (`hp_to_1b`), `bolts` (30+ ft/s runs), `competitive_runs`, `team_id`, and `age` (~36 KB) |
| `baseballsavant_percentile_rankings` | `baseballsavant.statcast` | `stats.advanced_metrics`, `stats.player_season` | 1–100 MLB Statcast percentiles across `xwoba`, `xba`, `xslg`, `brl`, `exit_velocity`, `hard_hit_percent`, `k_percent`, `bb_percent`, `whiff_percent`, `chase_percent`, `sprint_speed`, `oaa`, `bat_speed`, `squared_up_rate`, `swing_length` (~44 KB) |

## Key columns and units

- **Velocities** (`avg_hit_speed`, `max_hit_speed`, `ev50`, `fbld`, `gb`): **miles per hour (mph)**.
- **Launch angle** (`avg_hit_angle`): **degrees**.
- **Distances** (`max_distance`, `avg_distance`, `avg_hr_distance`): **feet**.
- **Running metrics** (`sprint_speed`, `hp_to_1b`): **feet per second** (MLB average ~27.0 ft/s;
  a `bolt` is any run ≥ 30.0 ft/s) and **seconds** from home plate to first base.
- **Rates vs percentages**:
  - `ba`, `est_ba`, `slg`, `est_slg`, `woba`, `est_woba` are **0–1+ decimal rates** (`"0.374"`).
  - `anglesweetspotpercent`, `ev95percent`, `brl_percent`, `brl_pa`, `pitch_usage`,
    `whiff_percent`, `k_percent`, `put_away`, `hard_hit_percent` are **0–100 percentages**
    (`"47.7"` = 47.7%, not `0.477`).
  - `actual_success_rate_formatted` and `adj_estimated_success_rate_formatted` on
    `baseballsavant_outs_above_average` include a literal trailing `%` (`"72%"`).
  - Columns on `baseballsavant_percentile_rankings` are **1–100 percentile ranks** where higher
    is always better for the selected role (99th percentile `k_percent` for a batter means one
    of the lowest strikeout rates in MLB).

## Quirks and gotchas

| Symptom | Cause and workaround |
|---|---|
| **`KeyError` looking up player name** | Five endpoints name the first column literally `"last_name, first_name"` (including a comma inside the key), while `baseballsavant_percentile_rankings` names it `"player_name"`. Always key joins on `"player_id"`. |
| **Diff sign looks inverted on `baseballsavant_expected_stats`** | Despite the column names `est_ba_minus_ba_diff`, `est_slg_minus_slg_diff`, and `est_woba_minus_woba_diff`, Savant computes **`actual - expected`** (e.g. `ba=0.280`, `est_ba=0.264` → diff `=+0.016`). Check the sign or recompute from the raw columns. |
| **Empty or unexpected response on `baseballsavant_outs_above_average`** | `type` is case-sensitive and **must be capitalized** (`Fielder`, `Pitcher`, or `Team`). Passing lowercase `fielder` does not match the upstream default. Also note `display_team_name` holds the club nickname (`"Nationals"`), not a 3-letter abbreviation, and `year` may be `""`. |
| **Sparse empty strings on `baseballsavant_percentile_rankings`** | Players who do not meet the minimum sample size for a specific metric still appear with `""` in those columns rather than `null`. Filter out `""` before casting to `int`. |
| **Pitcher vs batter columns differ on `baseballsavant_percentile_rankings`** | Setting `type="pitcher"` switches the CSV schema to pitching percentiles (fastball velocity, spin, extension, xERA, etc.) instead of batter columns like `bat_speed` or `oaa`. |
| **`baseballsavant_pitch_arsenal` returns ~2,750 rows (~370 KB)** | There is one row per `(player_id, pitch_type)` pair. Raise `min` (e.g. `"50"` or `"100"`) or pass `pitchType` (`"FF"`, `"SL"`, `"ST"`, `"CH"`) or `team` to shrink the response. |
| **All values are strings (`"9.9" > "10.1"`)** | CSV decoding keeps every cell as a string. Always cast to `float`/`int` before sorting or filtering numerically. |
| **HTML returned instead of CSV** | Occurs only if `csv` is overridden to something other than `"true"`. Keep the default `csv="true"`. |

## Cross-provider comparison

- **`mlb` (`statsapi.mlb.com`):** Exact companion provider. Join any `baseballsavant_*` row to
  `mlb_player`, `mlb_player_stats`, or `mlb_team_roster` directly on `player_id` == `personId`.
  Use `mlb` for live games, schedules, box scores, and official box-score leaders; use
  `baseballsavant` for batted-ball quality, expected stats, pitch arsenal value, sprint speed,
  and Statcast defense.
- **`stats.advanced_metrics`:** Joins `moneypuck` (NHL expected goals), `datagolf` (strokes
  gained), and other advanced analytics feeds across sports under the same capability tag.
- **`espn` (`baseball/mlb`) and bookmakers (`pinnacle`, `fanduel`, `betfair`, `kalshi`):**
  Pair `baseballsavant_expected_stats` (`woba` vs `est_woba` regression candidates) and
  `baseballsavant_pitch_arsenal` (starter pitch quality) with live MLB prices and schedules
  from `mlb` or `espn`.
