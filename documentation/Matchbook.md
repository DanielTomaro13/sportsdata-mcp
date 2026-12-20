# Matchbook Exchange API Documentation

Reference for **`api.matchbook.com/edge/rest`**, the public read-only Edge REST API of
the **Matchbook** peer-to-peer betting exchange (`src/sportsdata_mcp/specs/matchbook.yaml`).
Verified live 2026-12-20: every endpoint works without an API key or session login.

> **Why Matchbook belongs in an odds workflow.** Soft bookmakers embed a 4–8% overround
> and shade prices toward public action. Matchbook is a true **back/lay betting exchange**
> showing both sides of the order book plus available liquidity (`available-amount`) at
> every ladder level. Alongside `betfair`, `smarkets`, and `pinnacle`, it gives you an
> independent, sharp, de-vigged reference price for line shopping, arbitrage screening,
> and closing-line evaluation — with no Australian geo-lock and no credential setup.

## Contents

- [Authentication and required headers](#authentication-and-required-headers)
- [ID model and discovery workflow](#id-model-and-discovery-workflow)
- [Tools](#tools)
- [Reading the back/lay order book](#reading-the-backlay-order-book)
- [Quirks, units, and gotchas](#quirks-units-and-gotchas)
- [Cross-provider comparison](#cross-provider-comparison)
- [Not modelled](#not-modelled)

## Authentication and required headers

Read-only market data on `api.matchbook.com/edge/rest` requires **no API key**, no
account, and no session cookie (`requires_user_key: false`).

The edge gateway does require two HTTP headers on every request, both sent automatically
by the provider's `default_headers`:

| Header | Value | Why |
|---|---|---|
| `Accept` | `application/json` | Ensures JSON responses rather than content-negotiation errors. |
| `User-Agent` | `sportsdata-mcp/1.0` | Bare HTTP clients without an explicit user-agent are rejected by the gateway. |

Rate limiting is configured conservatively at `4` requests/second with automatic retry
on `429` and `5xx` responses.

## ID model and discovery workflow

Matchbook organises its exchange catalogue around numeric sport IDs, nested navigation
meta-tags, 64-bit numeric event IDs, and 64-bit numeric market IDs:

```
matchbook_sports(status="active")
   └─► sports[].id                     (small ints: 1 American Football, 3 Baseball, 15 Soccer, 112 Australian Rules)
matchbook_navigation()
   └─► meta-tags[]                     (SPORT → COUNTRY / COMPETITION → OTHER; gives category `id` & `url-name`)
matchbook_events(sport_ids=["15"], states="open", include_prices=true, price_depth=3)
   └─► events[].id                     (64-bit int event_id, e.g. 35067934936600002)
         ├─► matchbook_event(event_id)               → single event + embedded markets
         └─► matchbook_event_markets(event_id)       → paginated markets list (markets[].id = market_id)
               └─► matchbook_market(event_id, market_id)  → full runner back/lay price ladders
```

A single call to `matchbook_events` with `include_prices=true` already embeds each
event's markets and top-of-book prices, so you often only need `matchbook_event_markets`
or `matchbook_market` when you want deeper ladder levels (`price_depth`), secondary
markets on a big fixture, or a clean refresh of one specific market.

## Tools

| Tool | Group | Capabilities | What it returns |
|---|---|---|---|
| `matchbook_sports` | `matchbook.reference` | `sport.competitions_list` | Paginated active sports catalogue (`id`, `name`, `type`, `url-name`) for filtering events by `sport_ids`. |
| `matchbook_navigation` | `matchbook.reference` | `sport.competitions_list` | Top-level array of nested sport/competition `meta-tags` trees (`id`, `type`, `url-name`, `name`). |
| `matchbook_events` | `matchbook.exchange` | `sport.competition_screen`, `sport.in_play` | Paginated open/suspended/in-running events with volume, `in-running-flag`, `allow-live-betting`, and embedded markets. |
| `matchbook_event` | `matchbook.exchange` | `sport.match_detail`, `sport.event_markets` | Single event object by `event_id` with full metadata, `meta-tags`, and embedded markets. |
| `matchbook_event_markets` | `matchbook.exchange` | `sport.event_markets`, `sport.prices` | Paginated markets for one `event_id` including market type, winner count, volume, and runner price ladders. |
| `matchbook_market` | `matchbook.exchange` | `sport.event_markets`, `sport.prices` | Single market object by `event_id` + `market_id` with every runner's back/lay prices, available liquidity, and `withdrawn` status. |

## Reading the back/lay order book

Every runner in `matchbook_market` (and embedded markets in `matchbook_events`,
`matchbook_event`, and `matchbook_event_markets`) carries a single `prices` list whose
rows contain:

```json
{
  "available-amount": 532.21199,
  "currency": "EUR",
  "odds-type": "DECIMAL",
  "odds": 5.5,
  "decimal-odds": 5.5,
  "side": "back",
  "exchange-type": "back-lay"
}
```

- **Split by `side` first.** `prices[]` mixes `"back"` and `"lay"` levels in the same
  array. For any runner, the best available back price is the **highest** `decimal-odds`
  where `side == "back"`, and the best available lay price is the **lowest**
  `decimal-odds` where `side == "lay"`.
- **Implied probability and mid-price.** Decimal odds `d` correspond to raw implied
  probability `1 / d`. Taking the midpoint between `1 / best_back` and `1 / best_lay`
  (or normalising across all runners in a mutually exclusive market) yields the sharp
  exchange probability estimate.
- **Liquidity units.** `available-amount` is the resting stake available at that price
  in the returned `currency` (typically `EUR` for anonymous guest calls). Check
  `available-amount` before treating a thin outlier quote as a real market price.

## Quirks, units, and gotchas

| Quirk | Detail |
|---|---|
| **Hyphenated wire names** | Matchbook's REST query parameters (`per-page`, `exchange-type`, `odds-type`, `include-prices`, `price-depth`, `sport-ids`, `category-ids`, `tag-url-names`) and JSON fields (`sport-id`, `in-running-flag`, `decimal-odds`, `available-amount`, `meta-tags`) are hyphenated. Tool arguments expose clean Python `snake_case` names mapped via `api_name`, while JSON response keys stay hyphenated verbatim. |
| **Payload size on `matchbook_events`** | With `include_prices=true`, a single page of 20 events with full markets can exceed 400 KB. Keep `per_page` small (5–15) or filter by `sport_ids` / `tag_url_names`, or set `include_prices=false` during discovery and drill into `matchbook_market`. |
| **64-bit numeric IDs** | Core sport IDs are small integers (`1`, `3`, `15`, `112`), but event, market, runner, and newer sport IDs are 15–17 digit integers (e.g. `35067934936600002`). Always pass them verbatim without rounding. |
| **Top-level array on `matchbook_navigation`** | Unlike `matchbook_sports`, `matchbook_events`, and `matchbook_event_markets` (which return `{offset, per-page, total, ...}` envelopes), `matchbook_navigation` returns a **top-level JSON array**. |
| **Withdrawn runners** | Outright and racing markets retain non-runners with `withdrawn: true` and empty `prices: []`. Filter out `withdrawn: true` when summing market overrounds. |
| **Zero-volume new markets** | `volume: 0.0` is normal on freshly opened or long-horizon outright markets even when resting back/lay liquidity is already posted in `prices[]`. |

## Cross-provider comparison

Matchbook plugs directly into the shared `sport.*` capability tags:

- **`sport.prices` and `sport.event_markets`** → compare `matchbook_market` /
  `matchbook_event_markets` directly against `betfair_market_prices` (AU Betfair
  exchange), `smarkets_market_quotes` (Smarkets exchange, basis-point implied
  probabilities), and `pinnacle_matchup_markets` (Pinnacle sharp sportsbook, American
  odds), as well as soft books (`sportsbet`, `tab`, `pointsbet`, `unibet`, `fanduel`).
- **`sport.competitions_list`** → `matchbook_sports` and `matchbook_navigation` sit
  alongside `betfair_navigation`, `pinnacle_sports`, and `tab_sports`.
- **`sport.in_play`** → `matchbook_events` exposes `in-running-flag` and
  `allow-live-betting`, pairing naturally with live scores from `espn_scoreboard`,
  `nhl_scores`, or `betfair_scores`.

## Not modelled

- **Session login, account balances, and bet placement** (`/bpapi/rest/security/session`,
  `/edge/rest/v2/offers`, `/edge/rest/reports/*`) — trading and account-mutation
  surfaces are out of scope for a read-only data provider.
- **Historical matched-bet / settlement archives** — Matchbook's public Edge REST API
  serves open and active exchange markets rather than historical closing-odds archives
  (use `footballdatauk_season` for historical closing odds).
