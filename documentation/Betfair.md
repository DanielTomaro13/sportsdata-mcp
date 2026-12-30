# Betfair Exchange (Australia) API Documentation

Unofficial reference for the open **read-only web APIs** behind
`betfair.com.au/exchange`, keyed by the public `_ak` web key (a query param, not a
secret). Verified against live traffic (probed 2026-06-05). The exchange's
**back/lay prices are the sharpest "true odds"** of any book here.

> Comma-separated id params (`marketIds`, `eventIds`) are **`string_csv`** — pass a
> **list** (e.g. `["1.258654642"]`); the engine serialises to CSV. Market ids look
> like `1.258654642`; event ids are integers like `35680153`.

## Hosts

| Host | Role |
|---|---|
| `ero.betfair.com.au` | Market prices/state — the `bymarket` exchange odds feed. |
| `scan-inbf.betfair.com.au` | The navigation graph (sport → meeting → event → market). |
| `ips.betfair.com.au` | In-play service: scores, event details, timelines, broadcast. |
| `cos.betfair.com.au` | Cash-out availability. |

## Discovery flow

```
betfair_navigation(nodeIds=["EVENT_TYPE:7"], attachments=["MENU","EVENT","MARKET"], maxOutDistance=4)
   → walk the tree to EVENT / MARKET nodes
betfair_markets_by_event(eventIds=[eventId])     → every market for an event + prices
   └ or betfair_market_prices(marketIds=[marketId])  → price specific market ids
betfair_event_details(eventIds=[eventId])        → in-play event detail
betfair_scores(eventIds=[eventId])               → live score
```

`EVENT_TYPE` ids: `7` Horse Racing, `4339` Greyhounds, `1` Soccer, `2` Tennis,
`7522` Basketball, … (discover them from the navigation root).

## Exchange — group `betfair.exchange`

| Tool | Host / Path | Capability |
|---|---|---|
| `betfair_market_prices` | `ero` `…/readonly/v1/bymarket` | `sport.event_markets`, `sport.prices` |
| `betfair_markets_by_event` | `ero` `…/readonly/v1/byevent` | `sport.event_markets`, `sport.prices` (all markets for an event, by event id) |
| `betfair_cashout` | `cos` `/cashout-service/readonly/v1.0/availableCashoutMarkets` | — |

`betfair_market_prices` `types` (CSV, all default-on) selects the data sections:
`MARKET_STATE`, `MARKET_RATES`, `MARKET_DESCRIPTION`, `EVENT`, `RUNNER_DESCRIPTION`,
`RUNNER_STATE`, `RUNNER_EXCHANGE_PRICES_BEST` (the back/lay ladder),
`RUNNER_METADATA`, `MARKET_LINE_RANGE_INFO`. Prices/volumes are in `currencyCode`
(default `AUD`).

## Navigation — group `betfair.navigation`

| Tool | Host / Path | Capability |
|---|---|---|
| `betfair_navigation` | `scan` `/www/sports/navigation/v2/graph/bynode` | `sport.competitions_list` |

A graph walk: start from `nodeIds` (an `EVENT_TYPE:n`, `COMP:n`, or `EVENT:n`) and
walk `maxOutDistance` levels down (and `maxInDistance` up). Node types are
`EVENT_TYPE`, `MENU`, `EVENT`, `MARKET`. This is how you resolve market ids to feed
`betfair_market_prices`.

## In-play — group `betfair.inplay` (`ips`)

| Tool | Path | Capability |
|---|---|---|
| `betfair_scores` | `/inplayservice/v1/scores` | `sport.match_score` |
| `betfair_event_details` | `/inplayservice/v1/eventDetails` | `sport.in_play`, `sport.match_detail` |
| `betfair_event_timeline` | `/inplayservice/v1/eventTimeline` | `sport.match_score` (single event) |
| `betfair_event_timelines` | `/inplayservice/v1/eventTimelines` | `sport.match_score` (batch) |
| `betfair_scores_broadcast` | `/inplayservice/v1/scoresAndBroadcast` | `sport.match_score` |

## Cross-provider comparison

Betfair's exchange prices are the sharpest reference of all, so comparing them
against the soft books is the headline use:

- `sport.prices` → `betfair_market_prices` alongside `pinnacle_matchup_markets`,
  `tab_match`, `sportsbet_event_markets`.
- `sport.event_markets` → also `pointsbet_event`, `unibet_kambi_call`,
  `betr_sports_category`, `fanduel_sb_call`.
- `sport.match_score` → `betfair_scores` alongside `sportsbet_event_commentary`,
  `fanduel_sb_live_score`.

## Not modelled

- `apieds.betfair.com.au` (`next-races`, `meeting-races`, `sports-highlights`,
  `multimarkets`, `capi-content`) — sits behind a Cloudflare JS challenge that
  blocks datacenter IPs (it works from a residential browser). Racing is still
  fully covered via `betfair_navigation` (EVENT_TYPE:7) → `betfair_market_prices`.
- `appsync.navql.betfair.com.au/graphql` (`nextToJump`) — returns 401 without a
  logged-in session.
- `betfair-data-supplier` (herokuapp) — needs an `ssoid`.
- `ips/soccerEventStats` — returns `null` for most events; `tennis/cricketEventStats`
  and a generic `eventStats` don't exist (404). `scan …/facet/v1/search` rejects every
  param combination tried (DSC-0024); `ero …/bycompetition` / `…/byeventtype` 404 —
  `bymarket` + `byevent` are the only price endpoints.
## Account and placement

These tools use Betfair's official Exchange JSON-RPC API. They need
`BETFAIR_SESSION_TOKEN` and the user's own application key, passed as `appKey`.

| Tool | Method | What it does |
|---|---|---|
| `betfair_account_funds` | `getAccountFunds` | Available balance and exposure. |
| `betfair_current_orders` | `listCurrentOrders` | Unmatched and recent orders. |
| `betfair_cleared_orders` | `listClearedOrders` | Settled bets. |
| `betfair_place_orders` | `placeOrders` | Places a real BACK or LAY order. |
| `betfair_place_bet` | `placeOrders` | Same placement call. `side` is `BACK` or `LAY`. |
| `betfair_balance` | `getAccountFunds` | Available balance. |
| `betfair_open_bets` | `listCurrentOrders` | Current orders. |
| `betfair_cancel_orders` | `cancelOrders` | Cancels the unmatched remainder. Not a cash-out. |

`customerRef` is the idempotency key. Minimum stake is $1. The default approval
gate applies to place and cancel. Confirm with `betfair_current_orders`.
