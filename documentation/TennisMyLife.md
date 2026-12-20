# TennisMyLife (TML-Database) Documentation

Reference for **`raw.githubusercontent.com/Tennismylife/TML-Database/master`**, the
open-source ATP Tour match-by-match statistics and player biographical database
maintained by TennisMyLife. Free, keyless, no signup, no geo-block. Probed live
2026-12-20.

> **Why this exists alongside `wta` and `apitennis`.** The [WTA provider](WTA.md)
> covers women's tennis with a free official API, while `apitennis` requires a paid
> `API_TENNIS_KEY`. TennisMyLife fills the keyless men's ATP Tour gap — delivering
> Open Era match results and serve/return box-score statistics back to 1968, an
> ongoing-tournaments feed, and a complete ATP player biographical catalogue.

## Contents

- [Host, auth and format](#host-auth-and-format)
- [ID model and workflow](#id-model-and-workflow)
- [Tools](#tools)
- [Reading a match row](#reading-a-match-row)
- [Reading the player catalogue](#reading-the-player-catalogue)
- [Quirks, units and gotchas](#quirks-units-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Host, auth and format

| | |
|---|---|
| **Base URL** | `https://raw.githubusercontent.com/Tennismylife/TML-Database/master` |
| **Auth** | None (`type: none`, `requires_user_key: false`) |
| **Headers** | `User-Agent: sportsdata-mcp (+https://github.com/DanielTomaro13/sportsdata-mcp)`, `Accept: text/csv, text/plain, */*` |
| **Wire format** | CSV (`response_format: csv`) decoded automatically to JSON row arrays |
| **Rate limit** | Default 3 requests/sec with automatic 429/5xx retry |

All three endpoints publish raw CSV files on GitHub and declare `response_format: csv`.
The HTTP engine strips any leading UTF-8 BOM, drops trailing empty lines, and parses
each CSV into a JSON array of row objects keyed by the header line — so MCP callers
receive ordinary JSON objects rather than raw CSV text.

## ID model and workflow

TennisMyLife joins match files and the biographical database on ATP player IDs:

```
tennismylife_players                     → id, player, atpname, birthdate, height, hand, backhand, ioc
                                              ▲
                                              │ join on id == winner_id or loser_id
                                              ▼
tennismylife_ongoing                     → current tournament rows (same 50-column match schema)
tennismylife_season_matches(year=2025)   → full Open Era ATP season (~2,944 matches for 2025)
```

- **Tournament IDs (`tourney_id`)** take the form `{year}-{code}` — for example
  `2025-9900` (United Cup) or `2026-580` (Australian Open).
- **Player IDs (`id` / `winner_id` / `loser_id`)** follow ATP's four-character
  alphanumeric codes for modern players (`CD85` for Pablo Carreno Busta, `S0H2` for
  Alexander Shevchenko, `F0DM` for Arthur Fery) and six-digit zero-padded strings
  (`000001`) for historical entries in `ATP_Database.csv`.
- **Year parameter (`year`)** on `tennismylife_season_matches` accepts any four-digit
  Open Era season from `1968` through the current year. Use `2025` for a complete,
  frozen modern season (~620 KB, 2,944 matches).

## Tools

### `tennismylife.tennis`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `tennismylife_ongoing` | `tennismylife.tennis` | `sport.match_score`, `sport.match_boxscore`, `stats.player_match` | Match results and full serve/return box-score statistics for ongoing ATP tournaments (~18 KB, ~80 matches) |
| `tennismylife_season_matches` | `tennismylife.tennis` | `sport.match_score`, `sport.match_boxscore`, `stats.player_match`, `stats.player_game_log` | Every ATP Tour match for a given `{year}` back to 1968 with rankings, set scores and serve/return box scores (~620 KB for 2025) |
| `tennismylife_players` | `tennismylife.tennis` | `ref.players`, `stats.player_profile` | Complete ATP player biographical catalogue (~7,643 players, ~621 KB) with DOB, height, weight, turned-pro year, birthplace, coaches, hand, backhand and IOC code |

`tennismylife_ongoing` is placed first in `tennismylife.tennis` so `doctor` and
`coverage` probes fetch a compact (~18 KB) `text/plain` CSV with zero required
parameters.

## Reading a match row

Both `tennismylife_ongoing` and `tennismylife_season_matches` share the same 50-column
TML schema (an extension of the classic Sackmann ATP schema with an explicit `indoor`
flag):

| Column group | Columns | Notes |
|---|---|---|
| **Tournament** | `tourney_id`, `tourney_name`, `surface`, `draw_size`, `tourney_level`, `indoor`, `tourney_date`, `match_num` | `surface` is `Hard`/`Clay`/`Grass`/`Carpet`; `indoor` is `O` (outdoor) or `I` (indoor); `tourney_level` uses `G` (Grand Slam), `M` (Masters 1000), `A` (ATP 250/500/team), `F` (Finals), `D` (Davis Cup), `O` (Olympics) |
| **Winner / Loser** | `winner_id`, `winner_seed`, `winner_entry`, `winner_name`, `winner_hand`, `winner_ht`, `winner_ioc`, `winner_age`, `winner_rank`, `winner_rank_points` (and matching `loser_*`) | Heights in cm (`188`), age in decimal years (`33.467`), entry codes like `Q` (qualifier), `WC` (wild card), `LL` (lucky loser) |
| **Match** | `score`, `best_of`, `round`, `minutes` | `score` is space-separated set notation (`7-6(1) 6-4 6-1`), `best_of` is `3` or `5`, `round` uses `R128`, `R64`, `R32`, `R16`, `QF`, `SF`, `F`, `RR` |
| **Serve / Return** | `w_ace`, `w_df`, `w_svpt`, `w_1stIn`, `w_1stWon`, `w_2ndWon`, `w_SvGms`, `w_bpSaved`, `w_bpFaced` (and matching `l_*`) | Winner's return stats are derived directly from the loser's serve columns (e.g. winner return points won = `l_svpt - l_1stWon - l_2ndWon`) |

## Reading the player catalogue

`tennismylife_players` returns rows from `ATP_Database.csv` with twelve quoted columns:

| Column | Example | Meaning |
|---|---|---|
| `id` | `"000001"` / `"CD85"` | ATP / TML player identifier |
| `player` / `atpname` | `"Kodjo Charles Alipoe-Tchotchodji"` | Full legal/database name and ATP display name |
| `birthdate` | `"19930316"` | Compact `YYYYMMDD` string (not hyphenated ISO) |
| `height` / `weight` | `"188"` / `"80"` | Centimetres and kilograms when populated (empty string `""` when unknown) |
| `turnedpro` | `"2010"` | Year turned professional |
| `birthplace` / `coaches` | Free text | Birth city/country and listed coaches |
| `hand` / `backhand` / `ioc` | `"R"`, `"Two-Handed"`, `"TGO"` | Playing hand, backhand style, 3-letter IOC nationality code |

## Quirks, units and gotchas

| Symptom | Cause |
|---|---|
| **`"10" < "2"` when sorting ranks or aces** | Every CSV cell arrives as a **string** — cast `winner_rank`, `w_ace`, `minutes`, `winner_age`, etc. before arithmetic or numeric sorting. |
| **Dates fail ISO parsing** | `tourney_date` (`20241229`) and `birthdate` (`19930316`) are compact `YYYYMMDD` strings with no hyphens. |
| **Blank serve columns on older matches** | ATP match-level serve statistics (`w_ace`..`l_bpFaced`) only became consistently tracked starting in **1991**; earlier Open Era seasons and walkovers/retirements leave those fields empty (`""`). |
| **Large payloads (~620 KB)** | `tennismylife_season_matches` (~2,944 rows) and `tennismylife_players` (~7,643 rows) return full CSVs with no server-side filtering. If you configure `SPORTSDATA_MCP_MAX_BYTES`, allow at least 1 MB for this provider. |
| **HTTP 404 on `year`** | Years prior to `1968` or future uncreated seasons do not exist in the repository. |
| **`ATP_Database.csv` content type** | GitHub serves `ATP_Database.csv` as `application/octet-stream` rather than `text/plain`; the CSV decoder parses it normally, and `doctor` probes `tennismylife_ongoing` instead. |

## Cross-provider comparison

- **`sport.match_score` / `sport.match_boxscore` / `stats.player_match`** — pairs
  directly with `wta_tournament_matches` (women's tour) for complete keyless coverage
  of both ATP and WTA tennis, and complements `footballdatauk_season` as another
  multi-decade historical CSV dataset.
- **`stats.player_game_log`** — `tennismylife_season_matches` gives full-season ATP
  match logs alongside `wta_player_matches`, while `apitennis` covers live point-by-point
  scoring and odds if you supply a paid key.
- **`ref.players` / `stats.player_profile`** — `tennismylife_players` provides men's
  ATP biographical profiles alongside `wta_players` / `wta_player`. Player IDs are
  ATP/TML codes and do not map directly to bookmaker or ESPN IDs; join by normalized
  name and birthdate.

## Not modelled

- **Challenger / Futures / qualifying CSV dumps** — omitted to keep the tool surface
  focused on main-tour ATP matches without multi-megabyte archive downloads.
- **ATP historical rankings archives** — match rows already carry `winner_rank`,
  `winner_rank_points`, `loser_rank`, and `loser_rank_points` as of each tournament week.
