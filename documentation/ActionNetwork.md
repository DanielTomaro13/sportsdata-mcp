# Action Network API Documentation

Unofficial reference for **`api.actionnetwork.com/web`**, the public JSON backend that
powers actionnetwork.com's live odds boards and public betting split pages. No API key,
no signup, and no geo-block observed. Probed live 2026-12-20.

> **Why this exists alongside other odds providers.** Most keyless bookmaker feeds in this
> catalogue are Australian books (`sportsbet`, `tab`, `pointsbet`, `unibet`, `betr`,
> `entain`, `dabble`) plus `pinnacle` and `betfair`, while US sportsbook lines otherwise
> require a paid key on [The Odds API](TheOddsAPI.md). Action Network fills both gaps
> keyless: one call returns **multi-book US lines** (DraftKings, FanDuel, BetMGM, Caesars,
> bet365) alongside **Open** and **Consensus** lines — plus **public betting ticket % and
> money % splits**, which no other provider in this catalogue exposes.

## Contents

- [Authentication and headers](#authentication-and-headers)
- [Supported leagues and book IDs](#supported-leagues-and-book-ids)
- [The ID model and workflow](#the-id-model-and-workflow)
- [Tools](#tools)
- [Reading odds and public betting splits](#reading-odds-and-public-betting-splits)
- [Quirks, units, and gotchas](#quirks-units-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Authentication and headers

No user-supplied credentials are required (`auth: none`, `requires_user_key: false`).
However, Action Network's edge checks for standard browser request headers and may reject
bare automated clients without them. The spec automatically sends:

| Header | Value |
|---|---|
| `User-Agent` | Desktop Chrome user-agent string |
| `Origin` | `https://www.actionnetwork.com` |
| `Referer` | `https://www.actionnetwork.com/` |
| `Accept` | `application/json, text/plain, */*` |

Requests are rate-limited to 3 req/s by default with automatic retry on HTTP `429` and
`5xx` responses.

## Supported leagues and book IDs

Both scoreboard endpoints accept one of ten lowercase league slugs in the URL path:

`nfl`, `nba`, `mlb`, `nhl`, `ncaaf`, `ncaab`, `wnba`, `soccer`, `ufc`, `golf`

Sportsbooks are selected via the comma-separated numeric `bookIds` query parameter. Call
`actionnetwork_books` to inspect the full ~464-entry catalogue (which includes state-level
book variants and offshore/international lines). The most commonly used national and
benchmark IDs are pre-populated as defaults:

| `bookId` | Book / Benchmark | Notes |
|---:|---|---|
| `15` | **Action Network Consensus** | Market consensus line + home of public betting splits |
| `30` | **Open** | Opening line benchmark for tracking line movement |
| `68` | **DraftKings** | Major US sportsbook |
| `69` | **FanDuel** | Major US sportsbook |
| `75` | **BetMGM** | Major US sportsbook |
| `79` | **bet365** | Global / US sportsbook |
| `123` | **Caesars** | Major US sportsbook |

## The ID model and workflow

```text
actionnetwork_books                                  → books[].id (numeric bookIds)
      │
      ├─ actionnetwork_scoreboard(league, bookIds)   → games[] + multi-book American odds
      │                                                (compare bookId=30 Open vs 68/69/75/79/123)
      │
      └─ actionnetwork_public_betting(league, bookIds="15")
                                                     → games[] + bet_info (ticket % vs money %)
```

A typical line-shopping or reverse-line-movement (RLM) workflow takes two calls:

1. Call `actionnetwork_scoreboard` for a league (defaulting to `bookIds="15,30,68,69,75,123,79"`
   and `periods="event"`) to compare Opening (`30`), Consensus (`15`), and individual US
   sportsbook spreads, totals, and moneylines on every game.
2. Call `actionnetwork_public_betting` with `bookIds="15"` for the same league to pull
   public ticket counts (`num_bets`), ticket percentages, and money percentages, then
   flag games where line movement from Open (`30`) runs opposite to the majority ticket %.

## Tools

### `actionnetwork.odds`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `actionnetwork_books` | `actionnetwork.odds` | *(untagged — Action Network's own numeric book ID decoder)* | Complete ~464-book catalogue (`{books: [{id, display_name, abbr, source_name, parent_name, book_parent_id, meta}]}`) used to look up `bookIds`. |
| `actionnetwork_scoreboard` | `actionnetwork.odds` | `sport.event_markets`, `sport.prices`, `sport.match_score`, `sport.fixtures_by_date` | Full league scoreboard with game status, team metadata, rotation numbers, and multi-book American odds (`spread`, `moneyline`, `total`) across requested `bookIds` and `periods`. |
| `actionnetwork_public_betting` | `actionnetwork.odds` | `sport.event_markets`, `sport.prices` | League scoreboard enriched with public betting consensus splits — ticket % and money % per side alongside Consensus (`bookIds="15"`) odds and total tracked bets (`num_bets`). |

## Reading odds and public betting splits

Each game object inside `games[]` carries:

- `id`, `league_id`, `league_name`, `status`, `real_status`, `status_display`, `start_time`
- `away_team_id`, `home_team_id`, `winning_team_id`, `away_rotation_number`, `home_rotation_number`
- `teams[]` — team metadata (`id`, `full_name`, `abbr`, logo, record) matched to `home_team_id` / `away_team_id`
- `markets` — nested object keyed by **stringified `bookId`** (e.g. `"15"`, `"68"`), then by **period** (e.g. `"event"`), then by market type (`spread`, `moneyline`, `total`).
- On `actionnetwork_public_betting`, each outcome includes `bet_info` containing `tickets.percent` (share of bet count) and `money.percent` (share of handle), plus `num_bets` on the game object.

## Quirks, units, and gotchas

| Symptom / Detail | Explanation |
|---|---|
| **Soccer has no top-level `league` key** | For `nfl`, `nba`, `mlb`, `nhl`, `ncaaf`, `ncaab`, `wnba`, `ufc`, and `golf`, the top-level keys are `league`, `games`, `market_rules`, `content_live_count`. For **`soccer`**, the top-level `league` object is replaced by **`schedule_info`** (multi-competition slate). |
| **Odds are American format** | Prices arrive as signed integers such as `-110` or `+145`, not decimal odds. Convert before comparing against decimal feeds (`decimal = 1 + odds/100` for positive; `1 + 100/|odds|` for negative). |
| **Compact `YYYYMMDD` dates vs `week`/`season`** | Daily sports (`nba`, `nhl`, `mlb`, `ncaab`, `wnba`, `soccer`) filter by `date="YYYYMMDD"` (no hyphens, e.g. `20250209`). Weekly football leagues (`nfl`, `ncaaf`) typically ignore `date` and use `week` + `season` instead. |
| **Large payloads on deep slates** | Requesting 7+ `bookIds` on a heavy `ncaab` slate can exceed 1 MB. Narrow `bookIds` (e.g. `"15,30,68,69"`) when you only need a subset of books. |
| **Book IDs are string keys inside `markets`** | In JSON, `game["markets"]["68"]` uses the string `"68"`, even though `actionnetwork_books` lists `id: 68` as an integer. |
| **State-level book duplicates** | `actionnetwork_books` returns ~464 rows because regulated US operators appear per state (e.g. DraftKings NJ, NY, PA). Stick to the national/consensus IDs (`15, 30, 68, 69, 75, 79, 123`) unless you specifically need a state line. |

## Cross-provider comparison

- **`sport.event_markets` & `sport.prices`** → Compare `actionnetwork_scoreboard` US retail
  books (DraftKings `68`, FanDuel `69`, BetMGM `75`, Caesars `123`) against sharp benchmarks
  from `pinnacle_matchup_markets`, on-chain exchange markets on `sxbet_markets_active`,
  prediction-market prices on `kalshi_markets` / `polymarket_markets`, or AU retail lines
  (`sportsbet`, `tab`, `pointsbet`).
- **`sport.match_score` & `sport.fixtures_by_date`** → Pairs cleanly with official league
  depth providers (`nhl_scores`, `nba_scoreboard_today`, `mlb_schedule`, `espn_scoreboard`)
  when you want official box scores beside opening/closing US lines and public splits.
- **Public splits vs closing odds** → Combine live ticket/money splits from
  `actionnetwork_public_betting` with `footballdatauk_season` (soccer closing odds) or
  `actionnetwork_scoreboard` Open (`30`) vs Consensus (`15`) movement to quantify market
  steam.

## Not modelled

- **Futures (`/v1/futures/{league}`)** — live probe on 2026-12-20 returned HTTP `404`
  (`No Content found`), so futures are intentionally excluded until a live endpoint exists.
- **PRO / authenticated editorial articles & projections** — paywalled Action Network PRO
  picks and account sync endpoints are out of scope for a public keyless data feed.
