# Manifold Markets Documentation

Reference for **Manifold Markets** (`api.manifold.markets/v0`), modelled by
`src/sportsdata_mcp/specs/manifold.yaml`. Manifold is a community prediction-market
platform powered by an automated market maker (CPMM/DPM) where users create binary,
multiple-choice, and poll contracts across sports, politics, technology, and culture.

Probed live 2026-12-20 across all seven endpoints. Provider id `manifold`, groups
`manifold.markets` (5 tools) and `manifold.trades` (2 tools).

## Why Manifold is here

Polymarket and Kalshi cover flagship, high-liquidity contracts — championship futures,
elections, and major-league game lines. Manifold covers the **long tail**: season
awards (NBA MVP, Heisman, Ballon d'Or), coaching hires, trade-deadline props, draft
order, and niche tournament outcomes that regulated exchanges and sportsbooks rarely
price. Every read endpoint is completely public, needs no API key, and has **no
geo-gating** (unlike Polymarket, which drops connections at the edge from restricted
jurisdictions such as Australia).

## Authentication, host, and headers

- **Host:** `https://api.manifold.markets/v0` (replaces the legacy
  `https://manifold.markets/api/v0` path).
- **Auth:** None (`type: none`). All seven read endpoints work anonymously with no
  environment variables or credentials.
- **Headers:** Standard `Accept: application/json` and the default `sportsdata-mcp`
  `User-Agent`.
- **Rate limits & retries:** Default throttle `5 rps`, 30-second timeout, 2 retries on
  `429` and `5xx`.

## ID model and workflow

Manifold addresses markets by two interchangeable identifiers — a short alphanumeric
**market id** (`SLyEg9IU6Z`, called `contractId` on bet/position endpoints) and a
human-readable **URL slug** (`who-will-be-the-mvp-for-the-202627`, the trailing path
segment of `https://manifold.markets/<creator>/<slug>`). Topic categories are called
**groups** in the API and carry both a `groupId` and a `topicSlug`.

```
manifold_groups                       → topic {id (groupId), slug (topicSlug), name}
manifold_search_markets (term, sort)  → LiteMarket[] {id, slug, question, outcomeType, volume24Hours}
manifold_markets (groupId, userId)    → LiteMarket[] ordered by creation/update/bet time
   ├─ id   → manifold_market          → FullMarket {description, answers[], groupSlugs[], probability}
   ├─ slug → manifold_market_by_slug  → FullMarket (identical schema via URL slug)
   ├─ id   → manifold_positions       → ContractMetric[] {userId, totalShares, invested, payout, profit}
   └─ id   → manifold_bets            → Bet[] {amount, shares, outcome, probBefore, probAfter, createdTime}
```

Typical discovery flow for a sports question:

1. Call `manifold_search_markets` with a keyword (e.g. `term="NBA"`,
   `sort="24-hour-vol"`, `filter="open"`) or a `topicSlug` discovered from
   `manifold_groups`.
2. Inspect the returned `outcomeType`. For `BINARY` markets, top-level `probability`
   is already populated; for `MULTIPLE_CHOICE` markets, call `manifold_market` (or
   `manifold_market_by_slug`) to read the `answers[]` array and full resolution rules.
3. Call `manifold_bets` with `contractId` (or `contractSlug`) to inspect recent trade
   flow or reconstruct a tick-by-tick probability chart from `probBefore` / `probAfter`
   and `createdTime`.
4. Call `manifold_positions` with `marketId` and `order="shares"` or `order="profit"`
   to see the largest holders and conviction behind the current price.

## Tool reference

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `manifold_markets` | `manifold.markets` | `prediction.markets_list` | Top-level array of `LiteMarket` objects ordered by `created-time`, `updated-time`, `last-bet-time`, or `last-comment-time`; cursor-paginated with `before` and filterable by `groupId` or `userId` |
| `manifold_search_markets` | `manifold.markets` | `prediction.markets_list` | Top-level array of markets matching keyword `term`, `topicSlug`, `filter` (`open`, `closed`, `resolved`, closing windows), `contractType`, and ranking `sort` (`24-hour-vol`, `liquidity`, `score`, `newest`, etc.) |
| `manifold_market` | `manifold.markets` | `prediction.market_detail` | Single `FullMarket` object by `marketId`: full `description`, `textDescription`, `groupSlugs`, `pool`, `probability`, `resolution`, and per-option `answers[]` for multiple-choice questions |
| `manifold_market_by_slug` | `manifold.markets` | `prediction.market_detail` | Single `FullMarket` object by URL `slug` — identical schema to `manifold_market` when starting from a `manifold.markets` link |
| `manifold_groups` | `manifold.markets` | — (provider taxonomy) | Top-level array of up to 500 public topic groups (`id`, `slug`, `name`, `about`, `totalMembers`, `importanceScore`); paginate older groups with `beforeTime` |
| `manifold_bets` | `manifold.trades` | `prediction.trades`, `prediction.price_history` | Top-level array of public `Bet` objects (`contractId`, `amount`, `shares`, `outcome`, `answerId`, `probBefore`, `probAfter`, `limitProb`, `isFilled`, `createdTime`); filterable by `contractId`, `contractSlug`, `userId`, `username`, `beforeTime`, `afterTime` |
| `manifold_positions` | `manifold.trades` | `prediction.trades` | Top-level array of `ContractMetric` holder summaries (`userId`, `totalShares`, `maxSharesOutcome`, `invested`, `payout`, `profit`, `profitPercent`, `lastProb`) ordered by `profit` or `shares` |

## Quirks, units, and gotchas

- **Top-level arrays:** Five of the seven endpoints (`manifold_markets`,
  `manifold_search_markets`, `manifold_groups`, `manifold_bets`, `manifold_positions`)
  return bare JSON arrays rather than `{data: [...]}` envelopes. Only
  `manifold_market` and `manifold_market_by_slug` return a single JSON object.
- **Timestamps are Unix milliseconds:** Every timestamp (`createdTime`, `closeTime`,
  `lastBetTime`, `lastUpdatedTime`, `expiresAt`, and the `beforeTime` / `afterTime`
  query params) is a 13-digit millisecond epoch, not Unix seconds. Passing seconds
  silently matches the wrong era.
- **Probabilities are 0–1 floats, and BINARY-only at top level:** `probability`,
  `probBefore`, `probAfter`, and `limitProb` are decimals in `[0, 1]`. On
  `MULTIPLE_CHOICE` markets (such as season MVP markets), top-level `probability` and
  `pool` are omitted from list responses — call `manifold_market` or
  `manifold_market_by_slug` to inspect `answers[].probability`.
- **Mana vs real-money sizing:** Market `volume`, `volume24Hours`, `totalLiquidity`,
  bet `amount`, and position `invested`/`payout`/`profit` are denominated in Mana
  (play-money / sweepstakes currency depending on `token`), NOT USD. Compare
  probabilities across venues, never raw volume figures.
- **Unfilled limit orders appear in `manifold_bets`:** The `/bets` feed includes
  resting limit orders whose `amount` and `shares` are `0`, `isFilled` is `false`, and
  `limitProb` is set. Filter on `amount != 0` or `isFilled == true` when computing
  executed volume or trade-weighted prices.
- **No dedicated candlestick route:** Manifold does not publish an OHLC candle
  endpoint. Use `manifold_bets` with `contractId` and `order="asc"` (or `beforeTime` /
  `afterTime`) to reconstruct probability history from `probBefore` and `probAfter`.
- **`manifold_groups` payload size:** Each call returns up to 500 topic groups
  (~335 KB). Prefer `manifold_search_markets` with a keyword `term` when you do not
  specifically need to browse the topic catalogue.

## Cross-provider comparison

Tagged on the shared `prediction.*` capabilities alongside **Polymarket** and **Kalshi**
via `list_tools_by_capability`:

- **`prediction.markets_list`:** `manifold_markets` and `manifold_search_markets` sit
  next to `polymarket_markets` and `kalshi_markets` — compare play-money crowd
  probabilities against real-money prediction exchanges and de-vigged bookmaker lines
  (`sport.event_markets`).
- **`prediction.market_detail`:** `manifold_market` and `manifold_market_by_slug` pair
  with `polymarket_market` and `kalshi_market`.
- **`prediction.trades` & `prediction.price_history`:** `manifold_bets` and
  `manifold_positions` align with `polymarket_trades` / `polymarket_holders` /
  `polymarket_price_history` and `kalshi_trades` / `kalshi_candlesticks`.

## Not modelled

- **Order placement and market creation** (`POST /v0/bet`, `POST /v0/market`,
  `Authorization: Key ...`) — out of scope under the repo-wide read-only / no-money
  invariant.
- **User profile and comment social feeds** (`/v0/user/...`, `/v0/comments`) — omitted
  to keep the surface focused on market pricing, trade flow, and holder conviction.
