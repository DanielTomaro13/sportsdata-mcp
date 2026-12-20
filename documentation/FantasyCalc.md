# FantasyCalc API Documentation

Reference for **`api.fantasycalc.com`** — crowdsourced NFL dynasty and redraft trade
values computed from real completed trades across Sleeper, MyFantasyLeague (MFL),
ESPN, and Fleaflicker leagues. Free, keyless, refreshed every 3 hours. Probed live
2026-12-20 and 2026-12-21.

> **Why this is here alongside `sleeper`, `myfantasyleague`, and `espnfantasy`.** Those
> platform providers tell you *who owns whom* inside your league — rosters, scoring
> rules, matchups, and draft picks — but none of them price players in a trade market.
> FantasyCalc supplies **market-clearing trade values** parameterized by your exact
> league format (dynasty vs redraft, 1QB vs Superflex, league size, PPR, and tight-end
> premium) *plus* the **cross-platform player ID crosswalk** (`sleeperId`, `mflId`,
> `espnId`, `fleaflickerId`, `ffpcId`) that lets you value an entire Sleeper or MFL
> roster in a single join.

## Contents

- [Auth, headers and terms of service](#auth-headers-and-terms-of-service)
- [Cross-platform ID model and workflow](#cross-platform-id-model-and-workflow)
- [Tools](#tools)
- [Parameters and league-format matrix](#parameters-and-league-format-matrix)
- [Reading a valuation row](#reading-a-valuation-row)
- [Units, quirks and gotchas](#units-quirks-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Auth, headers and terms of service

No API key, token, or account is required (`requires_user_key: false`).

FantasyCalc's official Terms of Service explicitly permit programmatic access to
`GET /values/current`, whose valuations recalculate every **3 hours**. This provider
sends an honest `sportsdata-mcp` `User-Agent`, accepts `application/json`, and stays
conservative at `rate_limit_rps: 2` with transient retries on `429`/`5xx`. Do not poll
it in a tight loop — nothing changes faster than the 3-hour rebuild cadence.

## Cross-platform ID model and workflow

Every player row nests a `player` object carrying **six distinct platform IDs**:

| Field | Platform | Type / Example |
|---|---|---|
| `player.id` | FantasyCalc internal ID | integer (`9821`) |
| `player.sleeperId` | Sleeper (`sleeper`) | string (`"9221"`) |
| `player.mflId` | MyFantasyLeague (`myfantasyleague`) | string (`"16162"`) |
| `player.espnId` | ESPN Fantasy (`espnfantasy` / `espn`) | string (`"4429795"`) or `null` |
| `player.fleaflickerId` | Fleaflicker | string (`"17612"`) |
| `player.ffpcId` | FFPC | string (`"28741"`) or `null` |

Typical roster-valuation workflow:

```
1. sleeper_league(league_id)          → inspect scoring_settings (ppr, TE bonus) & roster_positions (SUPER_FLEX?)
2. sleeper_league_rosters(league_id)  → roster_id → players[] (Sleeper player IDs)
3. fantasycalc_values(isDynasty=true, numQbs=2, numTeams=12, ppr=1, tep="te+")
                                      → filter position != "PICK", join on player.sleeperId
4. Sum `value` per roster or evaluate both sides of a proposed trade (including future rookie picks!)
```

The exact same join works for `myfantasyleague` via `player.mflId` and for
`espnfantasy` via `player.espnId` (present on ~93% of dynasty rows; null on rookie
picks and some deep stashes).

## Tools

### `fantasycalc.nfl`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `fantasycalc_values` | `fantasycalc.nfl` | `stats.fantasy_projections`, `ref.players` | Top-level JSON array of ~423 dynasty entries (players + ~24 future rookie draft picks) or ~189 redraft entries, sorted by `overallRank`, with trade values, 30-day trends, tiers, and cross-platform player IDs |

## Parameters and league-format matrix

All five parameters map directly to query parameters on `GET /values/current`:

| Parameter | Type | Default | Valid values / notes |
|---|---|---|---|
| `isDynasty` | boolean | `true` | `true` for dynasty (~423 rows incl. draft picks); `false` for redraft (~189 rows). **Required upstream** — omitting returns HTTP 404. |
| `numQbs` | integer | `1` | `1` (standard 1QB) or `2` (Superflex / 2QB). **Required upstream** — omitting returns HTTP 404. |
| `numTeams` | integer | `12` | League size (typically `8`, `10`, `12`, `14`, or `16`). |
| `ppr` | number | `1.0` | `0` (standard/non-PPR), `0.5` (half-PPR), or `1` (full PPR). |
| `tep` | string | *(omitted)* | Optional tight-end premium: `"none"`, `"te+"` (+0.5 PPR for TEs), or `"te++"` (+1.0 PPR for TEs). Omit for standard scoring. |

Because this spec sets defaults on `isDynasty`, `numQbs`, `numTeams`, and `ppr`, even a
bare `fantasycalc_values()` call sends `isDynasty=true&numQbs=1&numTeams=12&ppr=1.0`
and returns HTTP 200.

## Reading a valuation row

Each element of the returned array represents one player (or future rookie pick):

| Field | Meaning |
|---|---|
| `value` | Primary crowdsourced trade value for the requested format (roughly 0–12,000 scale; top overall assets sit around 10,000–12,000) |
| `overallRank` / `positionRank` | 1-indexed overall and positional rank in the requested format |
| `trend30Day` | Signed 30-day change in `value` (`+315` rising, `-381` falling) |
| `redraftValue` | Player's single-season redraft trade value (`0` for future dynasty rookie picks) |
| `combinedValue` | Sum of dynasty and redraft value signals |
| `redraftDynastyValueDifference` / `…PercDifference` | Spread between redraft and dynasty valuation — highlights win-now veterans vs youth-premium dynasty assets |
| `maybeTier` | Positional/overall value tier integer (1 = elite tier) |
| `maybeAdp` | Average draft position when available (often `null` in-season) |
| `maybeTradeFrequency` | Relative trade volume share (`0.004` = 0.4% of tracked trades), `null` for picks |
| `maybeRosterPercent` | Fraction of tracked leagues rostering this player, on a **0–1** scale (`1.0` = 100%) |
| `player.maybeDraftInfo` | NFL draft provenance `{year, round, pick}` (`null` for UDFAs and fantasy picks) |

## Units, quirks and gotchas

| Symptom | Cause |
|---|---|
| **HTTP 404 `"Not found"` on raw URL** | Upstream requires both `isDynasty` and `numQbs`. The MCP tool defaults both so calls never omit them, and rejects unsupported `tep` values. |
| **HTTP 404 when passing `tep="te+++"`** | Verified live 2026-12-21: only `"none"`, `"te+"`, and `"te++"` are valid upstream. `"te+++"` returns HTTP 404 and is excluded from the schema enum. |
| **24 non-player rows in dynasty results** | Dynasty mode includes future rookie picks (`"2027 1st (Early)"`, etc.) with `player.position == "PICK"`, `redraftValue == 0`, and synthetic IDs like `"FP_2027_early_0"` in `sleeperId` and `mflId`. Filter `player.position != "PICK"` before joining to real NFL player tables. |
| **`maybeRosterPercent` looks tiny (`0.98`)** | It is a **0–1 fraction**, not a 0–100 percentage (`1.0` = 100% rostered). |
| **`maybeHeight` is `"69"` (string, not feet-inches)** | Height is stored as a **string in total inches** (`"69"` = 5'9"), while `maybeWeight` is an integer in pounds (`202`) and `maybeAge` is a decimal float (`24.8`). |
| **`maybe*` fields are frequently `null`** | Every field prefixed `maybe` (`maybeAdp`, `maybeOwner`, `maybeTeam`, `maybeDraftInfo`) can legitimately be `null` — handle nulls defensively. |
| **Non-skill positions occasionally appear** | Two-way or IDP-tagged prospects can appear with defensive position labels (e.g. `"CB"`). Do not assume `position` is strictly in `{"QB", "RB", "WR", "TE", "PICK"}`. |
| **Payload size (~330 KB dynasty / ~147 KB redraft)** | The API returns the full universe per call with no server-side search or pagination filter; filter client-side by `player.name`, `player.position`, or `player.sleeperId`. |

## Cross-provider comparison

- `stats.fantasy_projections` → pairs FantasyCalc's real-trade market valuations with
  platform rosters from `sleeper`, `myfantasyleague`, and `espnfantasy` (and NFL
  scoring/injury context from `espn` and `nflverse`).
- `ref.players` → unlike `sleeper_players` (14.6 MB raw, Sleeper-only IDs),
  `fantasycalc_values` returns the ~400 fantasy-relevant NFL players in ~330 KB with
  **five external platform IDs already mapped** (`sleeperId`, `mflId`, `espnId`,
  `fleaflickerId`, `ffpcId`).

## Not modelled

- **Internal trade-history, league-sync, and trade-calculator web routes** — omitted to
  respect FantasyCalc's Terms of Service, which specifically grant programmatic access
  to `GET /values/current`.
