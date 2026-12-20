# SX Bet API Documentation

Reference for **`api.sx.bet`**, the public REST read API of **SX Bet** — an on-chain
peer-to-peer (P2P) sports betting and prediction exchange powered by a central limit order
book (CLOB). Every discovery, fixture, market, and public trade-tape endpoint works
anonymously with no API key and no wallet signature. Probed live 2026-12-20.

> **Why this exists alongside Kalshi, Polymarket, and Pinnacle.** Kalshi and Polymarket
> cover broad event contracts alongside selected sports series, while Pinnacle provides
> sharp bookmaker lines. SX Bet is a **dedicated sports P2P CLOB exchange** spanning 30
> sports — basketball, hockey, baseball, football, soccer, tennis, MMA, golf, rugby,
> racing, and esports — with an open public trade tape (`/trades-v3/public`) showing real
> matched exchange fills without requiring an API key or regional account.

## Contents

- [Authentication and headers](#authentication-and-headers)
- [The ID model and workflow](#the-id-model-and-workflow)
- [Tools](#tools)
- [Odds and stake units](#odds-and-stake-units)
- [Quirks and gotchas](#quirks-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Authentication and headers

All read endpoints are completely open (`auth: none`, `requires_user_key: false`) on a
single base host:

| Host | Service | Auth |
|---|---|---|
| `https://api.sx.bet` | Sports, leagues, active fixtures, active/popular markets, v3 public trades | None |

Wallet EIP-712 signatures and API keys are only required for order submission, cancellation,
and user portfolio endpoints, which remain out of scope under the repo-wide read-only
invariant. Default throttling is 5 req/s with automatic retry on `429` and `5xx`.

## The ID model and workflow

```text
sxbet_sports                                → data[].sportId     (1=Basketball, 2=Hockey, 5=Soccer, 8=Football, …)
      │
      ├─ sxbet_leagues(sportId)             → data[].leagueId    (e.g. 1=NBA, 2=NCAA)
      │        │
      │        └─ sxbet_fixtures(leagueId)  → data[].eventId     (e.g. "L19767209" — REQUIRES leagueId!)
      │
      ├─ sxbet_markets_active(sportIds / leagueId / eventId)
      │                                     → data.markets[].marketHash ("0x…") + data.nextKey
      │
      ├─ sxbet_markets_popular()            → data[]             (featured / high-activity markets)
      │
      └─ sxbet_trades(marketHash / eventId) → data.trades[]      (recent matched fills, stakes, implied odds)
```

Recommended discovery sequence:

1. Start with `sxbet_sports` to obtain a numeric `sportId` (e.g. `1` = Basketball,
   `2` = Hockey, `3` = Baseball, `4` = Golf, `5` = Soccer, `6` = Tennis, `7` = MMA,
   `8` = Football, `9` = E Sports).
2. Call `sxbet_leagues` with `sportId` to find active `leagueId` values (e.g. `1` = NBA).
3. Call `sxbet_fixtures` with **`leagueId`** (never `sportId`) to list active games and
   their prefixed `eventId` strings (e.g. `"L19767209"`).
4. Call `sxbet_markets_active` filtered by `sportIds`, `leagueId`, or `eventId` (optionally
   setting `onlyMainLine=true` or `liveOnly=true`) to inspect binary outcome pairs and
   `marketHash` identifiers; paginate using `data.nextKey` as `paginationKey`.
5. Call `sxbet_trades` (globally or filtered by `marketHash` / `eventId`) to read recent
   matched fills, stake sizes, and executed prices, or `sxbet_markets_popular` for featured
   markets.

## Tools

### `sxbet.reference`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `sxbet_sports` | `sxbet.reference` | `sport.competitions_list` | All 30 supported sports (`{status: "success", data: [{sportId, label}]}`). |
| `sxbet_leagues` | `sxbet.reference` | `sport.competitions_list` | Leagues with `leagueId`, `label`, `sportId`, and `active` flag, optionally filtered by `sportId`. |

### `sxbet.markets`

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `sxbet_markets_active` | `sxbet.markets` | `prediction.markets_list`, `sport.event_markets` | Cursor-paginated active CLOB markets (`{status: "success", data: {markets: [...], nextKey}}`) with `marketHash`, outcomes, `teamOneName`/`teamTwoName`, `type`, `gameTime`, `sportXeventId`, `liveEnabled`, and `tradingModes`. |
| `sxbet_fixtures` | `sxbet.markets` | `sport.competition_screen` | Active fixtures for a required numeric `leagueId` (`{status: "success", data: [{leagueId, leagueLabel, sportId, eventId, participantOneId, participantTwoId, ...}]}`). |
| `sxbet_markets_popular` | `sxbet.markets` | `prediction.markets_list`, `sport.event_markets` | Curated trending/popular markets (`{status: "success", data: [...]}`). May return an empty `data` list when nothing is currently pinned. |
| `sxbet_trades` | `sxbet.markets` | `prediction.trades` | Recent v3 public trade fills (`{status: "success", data: {trades: [{tradeId, marketHash, isBettingOutcomeOne, isParlay, totalStake, totalReturn, weightedAverageOdds, betTime, gameTime, userAddress, ...}]}}`). |

## Odds and stake units

SX Bet represents trade prices and sizes as **string-encoded fixed-point integers** to
match its on-chain smart contracts. Always convert before presenting or comparing numbers:

1. **Implied probability & decimal odds (`weightedAverageOdds`)**:
   - Encoded as implied probability multiplied by **`10^20`** (20 decimal places).
   - Example from live probe: `weightedAverageOdds: "47238337003909025726"`.
   - Implied probability = `47238337003909025726 / 10^20 ≈ 0.47238` (47.24%).
   - Decimal odds = `10^20 / 47238337003909025726 ≈ 2.1169`.
   - Cross-check on the same live trade: `totalStake ("96876382") / totalReturn ("205080001") = 0.47238337`.
2. **Stakes and payouts (`totalStake`, `totalReturn`)**:
   - Encoded in atomic units of the settlement base token — typically **USDC (6 decimals)**,
     so `"96876382"` = **96.88 USDC** staked to return **205.08 USDC**.
3. **Timestamps**:
   - `sxbet_markets_active` returns `gameTime` as **Unix epoch seconds** (e.g. `1798255800`).
   - `sxbet_trades` returns `betTime` and `gameTime` as **ISO-8601 UTC strings** (e.g.
     `"2026-12-20T19:58:06.999Z"`).

## Quirks and gotchas

| Symptom / Detail | Explanation |
|---|---|
| **HTTP 400 on `sxbet_fixtures`** | `/fixture/active` **requires `leagueId`** (integer `>= 0`), **not** `sportId`. Passing `sportId` without `leagueId` returns 400 (`leagueId must be an integer number`). |
| **Plural `sportIds` vs singular `leagueId`** | `sxbet_markets_active` takes comma-separated `sportIds` (plural string, e.g. `"1,8"`) alongside singular `leagueId` (integer) and `eventId` (string with prefix, e.g. `"L19767209"`). |
| **`betGroup` and `type` are mutually exclusive** | On `sxbet_markets_active`, supply either `betGroup` or `type`, never both in the same request. |
| **`marketHash` overrides `eventId` on trades** | On `sxbet_trades`, if both `marketHash` and `eventId` are passed, `marketHash` takes precedence and `eventId` is ignored. |
| **Empty `data: []` on `sxbet_markets_popular`** | Valid response when SX Bet has no pinned featured markets at that moment; fall back to `sxbet_markets_active` with `sportIds` or `leagueId`. |
| **Two different pagination param names** | `sxbet_markets_active` passes `data.nextKey` back via **`paginationKey`** (`pageSize` 1–50), whereas `sxbet_trades` passes the cursor via **`nextKey`** (`perPage` 1–100). |
| **All payloads wrap in `{status, data}`** | Even error responses use NestJS JSON envelopes with real HTTP status codes (400/404). |

## Cross-provider comparison

- **`prediction.markets_list`** → Lines `sxbet_markets_active` and `sxbet_markets_popular` up
  directly alongside `kalshi_markets` and `polymarket_markets` for cross-exchange price and
  liquidity discovery.
- **`prediction.trades`** → Pairs `sxbet_trades` with `kalshi_trades` and
  `polymarket_trades` to compare real matched flow across three distinct event exchanges.
- **`sport.event_markets` & `sport.competition_screen`** → Compare SX Bet's P2P exchange
  fills against sharp sportsbook lines on `pinnacle_matchup_markets`, multi-book US lines +
  public splits on `actionnetwork_scoreboard` / `actionnetwork_public_betting`, or
  traditional exchanges like `betfair`.

## Not modelled

- **Legacy OrderBook V2 (`GET /orders`)** — live probe on 2026-12-20 returned HTTP `400`
  (`"OrderBook V2 is no longer supported"`), so it is intentionally omitted.
- **Order placement, cancellation, and account balances** — require EIP-712 wallet signing
  and private credentials; excluded under the read-only, no-money policy.
- **Realtime Centrifugo WebSockets (`wss://realtime.sx.bet`)** — streaming transport outside
  the REST MCP surface.
