# Palmerbet (Australia) API Documentation

Unofficial reference for the Palmerbet racing and account APIs modelled by
`src/sportsdata_mcp/specs/palmerbet.yaml`. Palmerbet runs on the BettingEdge
platform. The public fixture host answers racing cards with no login. Account
reads and bet placement need the user's own bearer token in
`PALMERBET_ACCESS_TOKEN`.

This page describes bookmaker HTTP contracts only. It does not include anyone's
credentials, account numbers, or tokens. Login itself is Auth0; this server does
not collect a password. Harvest a current access token from your own logged-in
session and put it in the environment.

> Shapes below were taken from Palmerbet's own client traffic as documented by
> the MarketMover capture notes (2026-09-08). Response shapes are **unverified**
> here: they have not been re-probed live from this repository's CI. Treat field
> names as the contract to inspect, and read the payload you actually receive.

## Hosts

| Host | Role |
|---|---|
| `fixture.palmerbet.online` | Meetings, races, markets, prices. No login. |
| `accounting-03.palmerbet.online` | Balance, bet history, placement, bet status. Bearer token. |
| `pricing.palmerbet.online:9698` | Combination price. The sports same-game pricer answers without a login. The racing certified price uses the bearer token. |

Every call carries `channel=website`. The fixture host has a daily quota; a 429
means stop polling, do not retry in a loop.

## Racing tools

| Tool | Path | What it returns |
|---|---|---|
| `palmerbet_next_to_jump` | `GET /fixtures/racing/nexttojump` | Races about to start. |
| `palmerbet_meetings` | `GET /fixtures/racing/{date}/{raceType}` | Meetings for HorseRacing, GreyhoundRacing or HarnessRacing. |
| `palmerbet_race` | `GET /fixtures/racing/{date}/{raceType}/{venue}/{raceNumber}` | Runners plus win/place market ids. |
| `palmerbet_market` | `GET /fixtures/racing/{raceType}/markets/{marketId}` | Outcome ids and `Fixed` current prices. |
| `palmerbet_srm_price` | `POST /{sportType}/price` | Certified price for a combination. Does not stake. |
| `palmerbet_sgm_price` | `POST /{sportType}/price` | Same-game / same-match multi price. Does not stake. |

A race's `eventId` and its market ids are what a bet names. The outcome `id` on
the market is the selection. `Fixed.current` of 0 means scratched or unpriced.
Race status words seen: `Open`, `Interim`, `Final`.

Venue path segments use the meetings feed title, upper-cased, including a
country suffix on overseas meetings.

## Account tools

These need `PALMERBET_ACCESS_TOKEN`. The user id in the balance path is the
BettingEdge user id from the token's own profile claim, not a display name.

| Tool | Path |
|---|---|
| `palmerbet_balance` | `GET /users/{userId}/balance` |
| `palmerbet_bet_history` | `GET /transactions` with an OData `$filter` |
| `palmerbet_bet_status` | `GET /bets/{betId}` |

History is the accounting transactions list. A row's `id` is the bet id.
Pending bets are those whose `payload.bet.status` is `Accepted`. Settled
winners are `Finalized` with a payout transaction.

## Placement

`palmerbet_place_bet` is `POST /bets?channel=website` with `Api-Version: 2.0`.
It stakes real money and is in the `palmerbet.write` group, which wildcards do
not enable. By default the server also requires bet approval before the call
leaves this process (`SPORTSDATA_REQUIRE_BET_APPROVAL`, default on).

The body names the stake in dollars, a fresh `referenceId` UUID, and legs with
market id, event id, outcome id, `product: Fixed`, and the confirmed decimal
`price`. A same-race multi uses `type: SameRaceMulti`. The answer is HTTP 202
with status `Processing`. Read `palmerbet_bet_status` until the status is
`Accepted`. `acct-bet-013` means the price changed: re-price, ask the user, and
only then place again.

Never retry a timed-out placement. Read the bet back by id. Cash-out is not
exposed: the client notes name a cash-out price change, and no cash-out request
was captured.

Minimum stake is not published as a hard floor in the client notes; start from
the book's own refusal rather than assuming a dollar minimum.

## What this provider does not do

- It does not log in, refresh Auth0, or solve a captcha. If placement answers
  that a captcha is required, stop. That check is the book's, and this server
  does not bypass it.
- It does not cash out.
- Live SignalR price pushes are not modelled; poll `palmerbet_market`.
