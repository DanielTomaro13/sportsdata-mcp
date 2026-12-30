# Picklebet (Australia) API Documentation

Unofficial reference for the Picklebet racing and account APIs modelled by
`src/sportsdata_mcp/specs/picklebet.yaml`. Picklebet runs on the Skrilla
platform. Racing cards are public Firestore documents. Placement and bet
history need the user's own bearer token in `PICKLEBET_ACCESS_TOKEN` and the
device id from that same session.

This page describes bookmaker HTTP contracts only. It does not include
credentials, tokens, or account details. Login is protected by the site's bot
check. This server does not automate that login and does not bypass the check.
Harvest a current access token from your own session.

> Shapes below come from Picklebet's public Firestore reads and the site's own
> betslip contract as captured in MarketMover notes (2026-09-09). Response shapes
> are **unverified**: they have not been re-probed live from this repository's CI.
> Firestore answers use
> typed values (`stringValue`, `integerValue`, `mapValue`). Read the payload you
> receive rather than assuming a flattened object.

## Hosts

| Host | Role |
|---|---|
| `firestore.googleapis.com` project `skrilla-c517f`, database `skrilla-sydney` | Public racing documents. No key. |
| `api.skrilla.com/application` | Account history, bet status, placement. Bearer token. |

## Racing tools

| Tool | Path |
|---|---|
| `picklebet_meeting` | `GET .../raceMeetings/{meetingId}` |
| `picklebet_race` | `GET .../racingEvents/{raceId}` |
| `picklebet_race_markets` | `GET .../racingEvents/{raceId}/markets` |

Markets include win, place, top 2/3/4, starting-price variants, and exotics.
`outcomes` is a map keyed by outcome id. Each outcome carries decimal `odds`,
runner number, and whether it is still active. Race status moves `OPEN` to
`CLOSED` to `FINAL`. A finished race document carries `results`.

There is no tote on this feed and no past-start form. Use another book for form.

A day's meeting list is a Firestore query rather than a simple GET. These tools
read a meeting, race, or market once you have the id. Ids are UUIDs.

## Account tools

| Tool | Path |
|---|---|
| `picklebet_sgm_price` | `POST /betting/odds` | Prices a same-event multi. Needs the session. |
| `picklebet_cashout_quote` | `GET /betting/cashout` | Cash-out quote only. Does not cash out. |
| `picklebet_bet_history` | `GET /entries/historical/` |
| `picklebet_bet_status` | `GET /entries/{entryId}` |

Both need the bearer and `x-deviceid`. History rows may carry selections under
`selectionsMap` rather than `selections`. Stake and paid amounts are in cents.
Status `SETTLED` with result `WIN` or `LOSE` is the settlement read.

Balance lives in a per-user Firestore document that needs a Firebase ID token,
which is a different credential from the Skrilla bearer. That read is not
exposed here, because shipping a second harvested token without a verified
exchange would invite the wrong credential.

## Placement

`picklebet_place_bet` is `POST /messages/betting-submit-slip`. It is in
`picklebet.write`, which wildcards do not enable, and the default approval gate
applies.

The body sends `currency: AUD`, `acceptOddsChanges: NONE`, `channel`, and bets
with `stake` in **cents**, a UUID `correlationId`, `stakeSource: AVAILABLE`, and
selections with the confirmed `odds` and `outcomeIds`. A non-UUID correlation id
is refused. The HTTP answer is 202 with a `messageId`. That means the slip was
taken for processing. The bet is on only after the book accepts it. Confirm with
`picklebet_bet_status` or `picklebet_bet_history`, and check stake and odds.

The accept/reject verdict is also written to the user's Firestore message
responses, which again need the Firebase ID token. The REST entry reads are the
confirmation path this server exposes.

Never retry a timed-out placement with a new correlation id.
`picklebet_cashout_quote` reads a cash-out quote. Cash-out execution is not
exposed.

## What this provider does not do

- It does not log in, solve the AWS WAF challenge, or mint Firebase tokens.
- It does not cash out.
- It does not stream Firestore listen channels; poll the race and markets.
