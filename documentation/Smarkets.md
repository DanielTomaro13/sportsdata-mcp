# Smarkets Exchange API Documentation

Reference for **`api.smarkets.com/v3`**, the public read-only v3 REST API of the
**Smarkets** betting and prediction-market exchange (`src/sportsdata_mcp/specs/smarkets.yaml`).
Verified live 2026-12-20: every market-data endpoint works with zero authentication.

> **Why Smarkets belongs in an odds and prediction workflow.** Smarkets operates a
> low-commission peer-to-peer exchange spanning both global sports (football, tennis,
> basketball, US sports, racing) and political/current-affairs event contracts. Because
> Smarkets prices every contract directly in **implied probability** (basis points on
> `0–10000`), it bridges traditional sports exchanges (`betfair`, `matchbook`) and
> binary prediction markets (`kalshi`, `polymarket`) in one clean keyless feed.

## Contents

- [Authentication and rate limits](#authentication-and-rate-limits)
- [ID model and discovery workflow](#id-model-and-discovery-workflow)
- [Tools](#tools)
- [Critical unit conversions (basis points & payout quantity)](#critical-unit-conversions-basis-points--payout-quantity)
- [Quirks and gotchas](#quirks-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Authentication and rate limits

All read-only endpoints under `https://api.smarkets.com/v3` are completely public and
require **no API key**, no session token, and no account (`requires_user_key: false`).
The provider sends standard `Accept: application/json` and `User-Agent` headers and
throttles requests to `4` requests/second with automatic retry on `429` and `5xx`.

All v3 URLs end with a **trailing slash** (`/events/`, `/markets/`, `/contracts/`,
`/quotes/`, `/volumes/`), which the spec preserves verbatim so requests do not incur
extra redirects.

## ID model and discovery workflow

Smarkets uses **string numeric IDs** across events, markets, and contracts. There are
two ways to discover active `event_id` values:

```
Fast path (sports):
  smarkets_popular_events(sport="football")
     └─► popular_event_ids[]                     (e.g. "45487640")

Full tree path (any sport or prediction market):
  smarkets_events(state="upcoming", type="football_match", limit=20)
     └─► events[]  (filter `bettable: true` — category parents have `bettable: false`)

Drill-down (same for both paths):
  smarkets_event_markets(event_id)               → markets[].id      (market_id)
     ├─► smarkets_market_contracts(market_id)    → contracts[]       (maps contract_id → name / HOME / DRAW / AWAY)
     ├─► smarkets_market_quotes(market_id)       → {contract_id: {bids, offers}}
     └─► smarkets_market_volumes(market_id)      → {volumes: [{market_id, volume, double_stake_volume}]}
```

Always call `smarkets_market_contracts` alongside `smarkets_market_quotes`: quotes are
keyed purely by opaque `contract_id` strings (`"123456789"`), so you need the contract
list to know which key is `"Home"`, `"Draw"`, `"Away"`, or `"Over 2.5"`.

## Tools

All six tools live in the single cohesive group `smarkets.exchange`:

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `smarkets_events` | `smarkets.exchange` | `sport.competition_screen`, `sport.in_play`, `prediction.events_list` | Paginated event tree nodes (`id`, `name`, `full_slug`, `parent_id`, `state`, `bettable`, `inplay_enabled`, `start_datetime`). |
| `smarkets_popular_events` | `smarkets.exchange` | `sport.competition_screen` | Curated list of trending `popular_event_ids` for one sport slug (e.g. `football`, `tennis`, `basketball`). |
| `smarkets_event_markets` | `smarkets.exchange` | `sport.event_markets`, `prediction.markets_list` | Every market on an event (`id`, `name`, `event_id`, `market_type`, `state`, `winner_count`, `inplay_enabled`). |
| `smarkets_market_contracts` | `smarkets.exchange` | `sport.event_markets` | All outcome contracts for a market (`id`, `name`, `competitor_id`, `contract_type`, `display_order`, `hidden`). |
| `smarkets_market_quotes` | `smarkets.exchange` | `sport.prices`, `prediction.market_prices` | Live bid/offer order book keyed by `contract_id` in implied-probability basis points (`0–10000`) and 1/10000th payout quantities. |
| `smarkets_market_volumes` | `smarkets.exchange` | *(untagged — volume only)* | Cumulative matched exchange volume (`volume` and `double_stake_volume`) for a market. |

## Critical unit conversions (basis points & payout quantity)

Smarkets quotes look very different from decimal bookmaker feeds. A live response from
`smarkets_market_quotes` has this shape:

```json
{
  "198765432": {
    "bids": [{"price": 2174, "quantity": 4139834}],
    "offers": [{"price": 3226, "quantity": 1328609}]
  }
}
```

Apply these conversions before comparing Smarkets against any sportsbook or exchange:

1. **Price → Implied Probability & Decimal Odds.**
   - `price` is an integer in **basis points (`0` to `10000`)** representing implied
     probability (`0.00%` to `100.00%`).
   - `implied_probability = price / 10000` (e.g. `2174` = `21.74%`, `3226` = `32.26%`).
   - `decimal_odds = 10000 / price` (e.g. `10000 / 2174 = 4.60`, `10000 / 3226 = 3.10`).
2. **Bids vs Offers (Lay vs Back).**
   - Because quotes are expressed in probability space (like binary contracts paying
     100% on win), `best_bid < best_offer`.
   - **`offers`** are resting sell orders you can **lift to BACK (buy)** the outcome
     (in the example above, `price: 3226` = back at `3.10` decimal / `32.26%` implied).
   - **`bids`** are resting buy orders you can **hit to LAY (sell)** the outcome
     (in the example above, `price: 2174` = lay at `4.60` decimal / `21.74%` implied).
3. **Quantity → Currency Payout & Stake.**
   - `quantity` is denominated in **1/10000ths of currency payout** (return if the
     contract wins, typically GBP or EUR).
   - `available_payout = quantity / 10000` (e.g. `4139834 / 10000 = 413.9834` in £/€).
   - `backer_stake = available_payout * (price / 10000)` (e.g. at `price = 3226` and
     `quantity = 1328609`, payout is `132.8609` and the stake required to take the whole
     level is `132.8609 * 0.3226 = 42.86`).

Treating raw `price` as decimal odds or raw `quantity` as currency units will be off by
a factor of `10,000` — always convert first.

## Quirks and gotchas

| Quirk | Detail |
|---|---|
| **HTTP 400 if `?limit=` is sent to `/markets/`** | Smarkets rejects `limit` on `/v3/events/{event_id}/markets/` with `REQUEST_VALIDATION_ERROR: Unknown query string properties: limit`. Accordingly, `smarkets_event_markets` intentionally exposes no `limit` parameter. |
| **Non-bettable parent nodes in `smarkets_events`** | Unfiltered `smarkets_events(state="upcoming")` returns top-level sport/category nodes (such as `Cycling`, `id: "102002"`, `bettable: false`) before individual fixtures. Filter by `type` (e.g. `football_match`), walk `parent_id`, check `bettable == true`, or start with `smarkets_popular_events`. |
| **Map-shaped quotes payload** | `smarkets_market_quotes` returns a top-level JSON dictionary keyed directly by `contract_id` strings — NOT `{"quotes": [...]}` and NOT a list. |
| **Comma-separated batch IDs** | Smarkets v3 natively accepts comma-separated IDs inside `{event_id}` and `{market_id}` path segments (e.g. `"45487640,45487633"`), letting you batch several events or markets in one round trip. |
| **Empty `bids` or `offers` on illiquid contracts** | Thin or newly opened markets can return empty `bids: []` or `offers: []` lists; guard before indexing `[0]`. |

## Cross-provider comparison

Smarkets spans both the `sport.*` exchange/sportsbook capabilities and the
`prediction.*` event-contract capabilities:

- **`sport.prices`** → compare converted Smarkets back/lay odds (`smarkets_market_quotes`)
  against `matchbook_market`, `betfair_market_prices`, `pinnacle_matchup_markets`, and
  soft books (`sportsbet`, `tab`, `pointsbet`, `unibet`, `fanduel`).
- **`prediction.market_prices` and `prediction.events_list`** → compare Smarkets
  probability order books directly against `kalshi_orderbook` / `kalshi_events` and
  `polymarket_book` / `polymarket_events` on shared sports futures and political events
  (Smarkets basis points divided by `10000` match Polymarket's `0–1` probability scale
  and Kalshi's `$0–$1` contract prices).
- **`sport.event_markets`** → `smarkets_event_markets` and `smarkets_market_contracts`
  sit alongside `matchbook_event_markets` and `betfair_markets_by_event`.

## Not modelled

- **Session login, order placement, cancellation, and account balances**
  (`/v3/sessions/`, `/v3/orders/`, `/v3/accounts/`) — trading and account-mutation
  surfaces are out of scope for a read-only data provider.
- **Authenticated streaming / WebSocket feeds** — only the stateless public REST v3
  read endpoints are modelled here.
