# nfelo Documentation

Reference for **`nfelo`** (`greerreNFL/nfelo`) — an open-source, market-aware NFL Elo
power-rating and spread-projection model published as CSV outputs on GitHub. Free,
keyless, and decoded automatically by the engine into JSON row arrays. Probed live
2026-12-20.

## Why this provider is here

Scoreboards (`espn`) and historical result archives (`nflverse`) tell you what happened;
sportsbooks tell you what the betting market is pricing right now. **`nfelo` supplies the
quantitative forecasting model layer for the NFL**, analogous to `squiggle` for the AFL:

- **32-team QB-adjusted Elo power ratings** (`nfelo_elo_snapshot`), separating base team
  strength (`nfelo_base`) from starting quarterback value (`qb_adj`) and translating the
  total rating into neutral-field points versus a league-average opponent (`pts_vs_avg`).
- **Weekly matchup projections** (`nfelo_predictions`) with projected home spreads and
  calibrated win probabilities for the current NFL slate.
- **Historical game-level Elo + market archive back to 2009** (`nfelo_games`) with full
  decomposition of every pre-game adjustment (home-field advantage, bye-week rest,
  divisional familiarity, turf/grass surface mismatch, travel/time-zone advantage, and
  538-style QB adjustments), opening and closing model lines, and closing cover
  probabilities.

## Authentication and headers

**No API key, token, or cookie is required.** All three endpoints are static CSV downloads
served directly from GitHub Raw:

```
https://raw.githubusercontent.com/greerreNFL/nfelo/main/output_data
```

Requests send the standard `sportsdata-mcp` `User-Agent` and `Accept: text/csv, text/plain, */*`.
Defaults apply 4 requests/second rate limiting, a 30-second timeout, and up to 2 retries
on `429` or `5xx` responses.

## Tools

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `nfelo_elo_snapshot` | `nfelo.nfl` | `stats.advanced_metrics`, `stats.model_predictions` | Current-week Elo power ratings for all 32 NFL teams: `nfelo_base`, `qb_adj`, `nfelo`, and `pts_vs_avg` (32 rows, ~3 KB) |
| `nfelo_predictions` | `nfelo.nfl` | `stats.model_predictions` | Current-week NFL matchup projections: projected home spread, home win probability, projected winner, and winner probability (~16 rows, <1 KB) |
| `nfelo_games` | `nfelo.nfl` | `stats.model_predictions`, `stats.closing_odds`, `stats.advanced_metrics` | Historical game-level Elo ratings, situational modifiers, opening/closing model lines, and cover probabilities since 2009 (~4,854 rows, ~1.45 MB) |

`nfelo_elo_snapshot` is placed first in `nfelo.nfl` (~3 KB, always 32 rows regardless of
the NFL calendar) so `sportsdata-mcp doctor` and `coverage` run a fast, reliable probe
year-round.

## ID model and workflow

`nfelo` adopts **`nflverse`'s exact identifiers** with zero translation needed:

1. **Team abbreviations (`team`, `home_team`, `away_team`)** — standard 2–3 letter
   nflverse codes (`SF`, `GB`, `MIA`, `KC`, `LA`, `LAC`, `LV`).
2. **Game IDs (`game_id`)** — `YYYY_WW_AWAY_HOME` (e.g. `2009_01_TEN_PIT`), identical to
   `nflverse_games.game_id`.

A typical analytical workflow:

1. Call `nfelo_elo_snapshot` to inspect current league-wide power rankings, QB
   adjustments (`qb_adj`), and neutral-field spreads (`pts_vs_avg`).
2. Call `nfelo_predictions` for the current week's projected home spreads and win
   probabilities, then compare them directly against live bookmaker spreads from
   `sportsbet`, `pinnacle`, `fanduel`, or `kalshi` / `polymarket`.
3. For historical model calibration or CLV backtesting, call `nfelo_games` and join on
   `game_id` with `nflverse_games` to combine nfelo's pre-game Elo differentials and
   situational modifiers with actual scores, weather, rest, and closing moneylines.

## Quirks, units, and gotchas

| Quirk or trap | What happens and how to handle it |
|---|---|
| **Leading unnamed index column `""`** | `elo_snapshot.csv` (`nfelo_elo_snapshot`) and `nfelo_games.csv` (`nfelo_games`) were exported by pandas with its default row index enabled, so their header begins with a leading comma (`,season,week,...` and `,game_id,starting_nfelo_home,...`). Python's `csv.DictReader` decodes this harmlessly as an extra key `""` (`"0"`, `"1"`, …) on every row object — simply ignore `""`. Note that `prediction_tracker.csv` (`nfelo_predictions`) does **not** have this leading index column. |
| **Spread sign convention (opposite of `nflverse`)** | `nfelo` uses **standard sportsbook home-spread notation**: **negative means the home team is favoured** (e.g. `GB` vs `MIA` with `nfelo_projected_home_spread = "-12.0"` and `nfelo_projected_home_win_probability = "0.862"`, or `2009_01_TEN_PIT` with `nfelo_home_line_close = "-4.5"`). By contrast, `nflverse_games.spread_line` stores home favourites as **positive** numbers. Negate `nflverse_games.spread_line` when comparing spreads across the two providers. |
| **All values are strings** | Because every endpoint uses `response_format: csv`, ratings (`"1719.08..."`), spreads (`"-12.0"`), probabilities (`"0.862"`), and integers (`"2026"`, `"15"`) arrive as JSON strings. Cast to `float` or `int` before arithmetic or sorting. |
| **Probabilities are 0–1 decimals** | `nfelo_projected_home_win_probability`, `projected_winner_probability`, `nfelo_home_probability_open`, `nfelo_home_probability_close`, and `nfelo_home_cover_prob_close` are decimals in `[0, 1]` (e.g. `0.862` = 86.2%), unlike `squiggle` where confidence is a 0–100 percentage. |
| **Empty cells in historical rows** | Early seasons in `nfelo_games` leave some optional market/EV columns blank (`""`). Guard numeric casts against empty strings. |
| **Large archive file (`nfelo_games`)** | `nfelo_games.csv` is ~1.45 MB (~4,854 rows back to 2009). If a tight `SPORTSDATA_MCP_MAX_BYTES` limit is active, either raise `providers.nfelo.max_response_bytes` or stick to `nfelo_elo_snapshot` (3 KB) and `nfelo_predictions` (<1 KB) for current-week queries. |

## Cross-provider comparison

- **`stats.model_predictions`** — joins `squiggle` (41 AFL forecasting models) as a
  keyless third-party forecasting model provider. Where `squiggle` covers AFL, `nfelo`
  covers NFL with market-regressed Elo ratings and QB adjustments.
- **`stats.closing_odds`** — joins `nflverse` and `footballdatauk` for historical
  backtesting. Joining `nfelo_games` and `nflverse_games` on `game_id` pairs model
  open/close spreads, Elo modifiers, and cover probabilities with full box-score scores,
  weather, coaches, and closing moneylines.
- **`stats.advanced_metrics`** — complements basic NFL scores (`espn`) with team-level
  QB-adjusted power ratings (`nfelo_base`, `qb_adj`, `nfelo`, `pts_vs_avg`) and game-level
  modifier breakdowns (`hfa_mod`, `home_bye_mod`, `home_net_qb_mod`, `dif_surface_mod`,
  `home_time_advantage_mod`).

## Not modelled

- **`wt_ratings.csv`** — returned HTTP 404 on live probe (2026-12-20) and is deliberately
  excluded so every exposed tool resolves cleanly.
