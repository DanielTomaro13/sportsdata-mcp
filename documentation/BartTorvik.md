# BartTorvik T-Rank Documentation

Reference for **`barttorvik.com`** — Bart Torvik's T-Rank analytics dataset for NCAA
Division I men's basketball. Free, keyless, published as static per-season CSVs (going
back to the 2007–08 season) plus a current-season NCAA Tournament team-sheets JSON
snapshot. Probed live 2026-12-20 and 2026-12-21.

> **What this adds over `ncaa` and `espn`.** [NCAA.md](NCAA.md) and [ESPN.md](ESPN.md)
> give you schedules, live scoreboards, conference standings, and AP/Coaches polls.
> BartTorvik supplies the **tempo-free analytics and bracketology layer** that
> basketball models and bettors actually work from: opponent-adjusted offensive and
> defensive efficiency (`adjoe` / `adjde`), **Barthag** power ratings, **Wins Above
> Bubble (WAB)**, strength of schedule, Dean Oliver's **Four Factors**, and NCAA
> Selection Committee team-sheet composite rankings.

## Contents

- [Auth and headers](#auth-and-headers)
- [Year convention and workflow](#year-convention-and-workflow)
- [Tools](#tools)
- [Reading the three datasets](#reading-the-three-datasets)
- [Units, quirks and gotchas](#units-quirks-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Auth and headers

No API key, token, or account is required (`requires_user_key: false`).

`barttorvik.com` sits behind Cloudflare and serves a browser challenge on dynamic PHP
endpoints and suspicious bots. This provider therefore ships a standard Chrome-like
`User-Agent` header (`Mozilla/5.0 ... Chrome/131.0.0.0 Safari/537.36`) and throttles to
`rate_limit_rps: 2` with transient retries on `429`/`5xx`. Static season CSVs
(`/{year}_team_results.csv`, `/{year}_fffinal.csv`) and `/teamsheets.json` serve
cleanly with HTTP 200 and zero bot challenges.

## Year convention and workflow

There are no opaque numeric team IDs. Every dataset keys teams by BartTorvik's
canonical school name (`"Houston"`, `"Duke"`, `"Michigan"`, `"UNC Asheville"`).

Season files use the **season-ending calendar year**:

- `year: 2025` → the **2024–25** NCAA D-I season (completed, permanently frozen).
- `year: 2026` → the **2025–26** NCAA D-I season.
- Historical coverage starts at **`year: 2008`** (2007–08) and runs continuously to the
  current season.

Typical workflow:

```
barttorvik_team_results(year=2025)  → team, conf, adjoe, adjde, barthag, WAB, adjt
barttorvik_four_factors(year=2025)  → join on TeamName == team for eFG%, FTR, OR%/DR%, TO%
barttorvik_teamsheets()             → current-season NET + Resume/Quality avg by team name
```

Because `barttorvik_team_results` and `barttorvik_four_factors` cover the exact same
D-I universe (~364–365 schools per season), joining on `team` == `TeamName` gives you
efficiency ratings, projected records, SOS, and all Four Factors in two calls.

## Tools

### `barttorvik.ncaab`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `barttorvik_four_factors` | `barttorvik.ncaab` | `stats.advanced_metrics`, `stats.team_season` | Per-team season Four Factors (`eFG%`, `FTR`, `OR%`, `DR%`, `TO%`) and 2P/3P/FT/assist shooting splits, offensive and defensive (~78 KB CSV parsed to JSON) |
| `barttorvik_team_results` | `barttorvik.ncaab` | `stats.advanced_metrics`, `stats.team_season`, `stats.model_predictions`, `sport.rankings` | Full T-Rank table (~365 teams): `adjoe`, `adjde`, `barthag`, `WAB`, `adjt`, SOS splits, and projected overall/conference records (~214 KB CSV parsed to JSON) |
| `barttorvik_teamsheets` | `barttorvik.ncaab` | `sport.rankings`, `stats.advanced_metrics` | Current-season NCAA Tournament team-sheet ranking matrix (NET, resume avg, quality/predictive avg) for all ~365 D-I teams (~74 KB JSON) |

## Reading the three datasets

### `barttorvik_team_results` (`/{year}_team_results.csv`)

Parsed by the engine's CSV decoder (`response_format: csv`) into a list of ~364–365
dicts, one per D-I team, sorted by T-Rank (`rank = "1"` first). Key columns:

| Column | Meaning |
|---|---|
| `rank`, `team`, `conf`, `record` | National T-Rank, school name, conference code (`B12`, `SEC`, `B10`, `ACC`), W–L string |
| `adjoe` / `oe Rank` | Adjusted offensive efficiency — points scored per 100 possessions against an average D-I defense |
| `adjde` / `de Rank` | Adjusted defensive efficiency — points allowed per 100 possessions against an average D-I offense (lower is better) |
| `barthag` | Power rating in `(0, 1)` — estimated win probability against an average D-I team on a neutral floor |
| `proj. W`, `Proj. L`, `Pro Con W`, `Pro Con L` | Model-projected final overall and conference wins/losses (equal actuals once the season finishes) |
| `sos`, `ncsos`, `consos`, `elite SOS` | Overall, non-conference, conference, and elite strength-of-schedule ratings |
| `WAB`, `WAB Rk` | **Wins Above Bubble** — wins above or below what an average NCAA Tournament bubble team would record against the same schedule |
| `adjt` | Adjusted tempo — possessions per 40 minutes |
| `FUN`, `Fun Rk` | BartTorvik's "Luck / Fun" index measuring actual wins vs efficiency expectations |

### `barttorvik_four_factors` (`/{year}_fffinal.csv`)

Parsed via `response_format: csv` into ~364–365 team objects containing Dean Oliver's
Four Factors plus shooting and assist profiles:

- **Shooting efficiency:** `eFG%`, `eFG% Def`, `3P%`, `3pD%`, `2p%`, `2p%D`, `ft%`, `ft%D`
- **Shot selection & creation:** `3P rate`, `3P rate D`, `arate` (assist rate), `arateD`
- **Free-throw rate:** `FTR`, `FTR Def` (FTA per 100 FGA)
- **Rebounding & turnovers:** `OR%`, `DR%`, `TO%`, `TO% Def.`

### `barttorvik_teamsheets` (`/teamsheets.json`)

Returns a **2-element JSON array** `[rows_list, rows_by_team_dict]` containing the
exact same ~365 D-I teams in two layouts — element `[0]` is a list of 10-element
positional arrays, and element `[1]` is an object mapping each team name directly to
its 10-element array (prefer element `[1]` for O(1) lookup by school name).

Each 10-element array has the shape:

```jsonc
[
  "Houston",           // [0] Team name
  2.0,                 // [1] NET rank (standalone NCAA Evaluation Tool rank)
  1.0,                 // [2] Resume metric rank #1 (KPI / SOR / WAB family)
  7.0,                 // [3] Resume metric rank #2
  3.6666666666666665,  // [4] Resume average = mean([2], [3], [9])
  3.0,                 // [5] Predictive/quality rank #1 (BPI / KenPom / T-Rank family)
  2.0,                 // [6] Predictive/quality rank #2
  2.0,                 // [7] Predictive/quality rank #3
  2.3333333333333335,  // [8] Quality average = mean([5], [6], [7])
  3.0                  // [9] Resume metric rank #3
]
```

Lower numbers are better across every numeric slot (1.0 is #1 nationally).

## Units, quirks and gotchas

| Symptom | Cause |
|---|---|
| **`"10"` sorts before `"2"`** | Both CSV tools (`barttorvik_team_results`, `barttorvik_four_factors`) return **strings** for every field. Always cast to `float`/`int` before comparing or computing spreads. |
| **Duplicate `Rk`/`rk` in `barttorvik_four_factors`** | The raw `fffinal.csv` header repeats `Rk` eight times and `rk` ten times after each metric. Python's `csv.DictReader` keeps only the **last** `Rk` (`TO% Def.` rank) and last `rk` (`arateD` rank). Treat `Rk`/`rk` as unreliable and compute ranks from the metric values directly. |
| **Extra `null` key in `barttorvik_four_factors`** | `fffinal.csv` ships 41 data values per row against 37 header columns; the 4 unnamed trailing columns land under key `null` (`None` in Python). All 19 named stat columns (`TeamName`, `eFG%`, …, `arateD`) are unaffected. |
| **Inconsistent column casing and punctuation** | `barttorvik_team_results` mixes `proj. W` (lowercase `p`), `Proj. L` (uppercase `P`), `ncsos` (no underscore), `Con Rec.`, and `WAB`. `barttorvik_four_factors` uses `TeamName` (not `team`) and mixes `3P%` with `3pD%` and `2p%D`. Match exact header spelling. |
| **Duplicate `rank` column in `barttorvik_team_results`** | `rank` appears at column 0 (overall T-Rank) and column 9 (Barthag rank); both carry the identical rank value, so `row["rank"]` is accurate. |
| **`year < 2008` or future year returns HTML instead of 404** | BartTorvik responds to missing year CSVs with `HTTP 302 -> /`. Use `year >= 2008` through the active season. |
| **Percentage scale difference** | In `barttorvik_four_factors`, percentages are on a **0–100** scale (`"52.0"` = 52.0%). In `barttorvik_team_results`, `barthag`, `sos`, and `Conf Win%` are **0–1** fractions (`"0.9836"`). |
| **Team names don't match ESPN/NCAA verbatim** | BartTorvik uses compact school names (`"UNC Asheville"`, `"Arkansas Pine Bluff"`, `"UConn"`). Match defensively when joining against `ncaa` or `espn`. |

## Cross-provider comparison

- `stats.model_predictions` → joins `squiggle` (AFL forecasting models) as the NCAA
  basketball efficiency & win-projection counterpart. Compare BartTorvik's neutral-site
  efficiency spread (`(adjoe_A - adjde_B) - (adjoe_B - adjde_A)`, tempo-scaled via
  `adjt`) against live college basketball markets on `pinnacle`, `fanduel`, `kalshi`,
  or `sportsbet`.
- `sport.rankings` → complements `ncaa_rankings` (AP and Coaches polls) with the
  selection-committee resume and predictive quality rankings in `barttorvik_teamsheets`.
- `stats.advanced_metrics` / `stats.team_season` → pairs with `espn` and `ncaa`
  scoreboards/standings to bring KenPom-class tempo-free efficiency into college
  basketball analysis with zero API key.

## Not modelled

- **`/getadvstats.php`** (player-level advanced stats) — live-tested on 2026-12-20 and
  returned **HTTP 405 HTML Cloudflare Human Verification**. Deliberately excluded to
  keep every registered tool 100% reliable without bot-challenge evasion.
- **Game-by-game play-by-play and schedule PHP pages** (`gamestat.php`, `schedule.php`)
  — HTML/challenge-gated surfaces; use `espn` or `ncaa` for daily college scoreboards.
