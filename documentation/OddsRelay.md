# OddsRelay (`oddsrelay`): UK and Irish odds, already matched to the exchange

**10 tools · BYO key · shapes checked by the vendor, not by this project**

[OddsRelay](https://oddsrelay.io) serves odds from bookmakers and exchanges in the UK and Ireland
and 20 more regions. This spec covers the lookups, the matched odds, the raw odds and past odds.

## Why this one is worth the signup

The other aggregators here list each bookmaker's price. OddsRelay's matched odds put the lay price
from Betfair, Smarkets and Matchbook, and the money waiting at it, on the same row as the
bookmaker's price. For British and Irish racing they also carry each-way terms, extra places and
best odds guaranteed. Matching two sources by team or horse name is the slow part of any back and
lay tool, and here it is done.

For Australian bookmakers, use the direct providers in this catalogue: they go deeper.

## Getting a key

Sign up at <https://oddsrelay.io>. Free gives you 50,000 tokens for 14 days from sign-up, with no
card, then no tokens until you choose a [plan](https://oddsrelay.io/pricing), on the same key.

```bash
export ODDSRELAY_API_KEY=your_key_here
```

The key goes in an `x-api-key` header. Without one, calls return `401` with
`{"error":{"code":"missing_api_key"}}`. `oddsrelay_status` works with no key.

## Tokens: name what you want

A call's price follows how much it asks for. The whole UK matched board costs 10,000 tokens.
Horse racing at two bookmakers costs a handful. So name `sports`, `bookmakers` and `markets`.

Past odds work the other way. A page has one price, however much is on it, so ask for one large
page: up to 250 events of a past board, or 50 of closing odds.

Add `quote: true` to any odds call to get its price back instead of the odds. The quote is free, and
so are the lookups.

## Tools

| Tool | Tokens | What it gives you |
|---|---|---|
| `oddsrelay_sports` | free | Sports and competitions with odds now, and their keys. Start here |
| `oddsrelay_bookmakers` | free | Bookmakers and exchanges in a region, and their keys |
| `oddsrelay_events` | free | Events with their ids and start times, no prices |
| `oddsrelay_matched_odds` | by request | Back and lay prices on one row. `type` picks standard, each-way, extra-place, bog, 2up or dutching. UK and Ireland |
| `oddsrelay_raw_odds` | by request | Every bookmaker's own prices, in any region |
| `oddsrelay_event_odds` | by request | Everything held for one event |
| `oddsrelay_past_odds` | by the page | The board as it stood at a past moment |
| `oddsrelay_closing_odds` | by the page | First and last price before the start, high, low and number of moves |
| `oddsrelay_usage` | free | Tokens used and left |
| `oddsrelay_status` | free, no key | Whether each product is being served |

Past odds begin on 17 October 2026 in the UK and Ireland and on 16 November 2026 elsewhere. They go by
an event's `sport_key`, never by its `competition_key`: name a whole sport, or the start of a `sport_key`.

## Examples

What is the best win price on each runner, and what would it cost to lay it?

```
oddsrelay_matched_odds(type="standard", sports=["horse_racing"], bookmakers=["bet365","sky_bet"])
```

How did bet365's prices look at 9:35 on 21 December?

```
oddsrelay_past_odds(date="2026-12-21T09:35:00Z", sports=["horse_racing"], bookmakers=["bet365"])
```

## What is verified

OddsRelay wrote this spec and ran every example with a live key on 24 December 2026. The response
hints are what came back. This project holds no key of its own, so the spec keeps
`shapes_verified: false`.
