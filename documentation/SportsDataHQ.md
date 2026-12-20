# SportsDataHQ (`sportsdatahq`): nine sports, one key

**24 tools · BYO key · shapes unverified**

[SportsDataHQ](https://sportsdatahq.com) serves NHL, NFL, NBA, MLB, soccer, tennis, golf,
MMA and cricket data behind one REST API. This spec carries a small, useful subset: the
schedule, the standings (or rankings for tennis) and the market lines for each sport. The
full catalogue has 250+ tools, including box scores, play-by-play, player props, ratings
and projections. It is listed at [sportsdatahq.com/docs](https://sportsdatahq.com/docs)
and is also served as a remote MCP at `https://mcp.sportsdatahq.com/mcp/<sport>`.

## Getting a key

The free tier is 1,000 credits a month with no card. Sign up at
[app.sportsdatahq.com/signup](https://app.sportsdatahq.com/signup), then:

```bash
export SPORTSDATAHQ_API_KEY=your_key_here
sportsdata-mcp serve --groups "free,sportsdatahq.*"
```

Groups are split per sport (`sportsdatahq.nhl`, `sportsdatahq.nfl`, `sportsdatahq.nba`,
`sportsdatahq.mlb`, `sportsdatahq.soccer`, `sportsdatahq.tennis`, `sportsdatahq.golf`,
`sportsdatahq.mma`, `sportsdatahq.cricket`), so you can enable only the sports you need.

The key is sent as an `x-api-key` header. `Authorization: Bearer <key>` also works on the
API, but this spec uses the header form.

## How requests look

Every tool is `POST https://api.sportsdatahq.com/v1/<sport>/<tool>` with the arguments as
a JSON body. All arguments are optional unless a tool says otherwise. Without a key the
API answers `401` with a `Missing API key` message, which is also what you see here if the
variable is unset.

## Tools

| Tool | Sport | What it gives you |
|---|---|---|
| `sportsdatahq_nhl_get_schedule` | nhl | Upcoming games or matches for the next N days, or a date or range |
| `sportsdatahq_nhl_get_standings` | nhl | Standings, by season, conference or division |
| `sportsdatahq_nhl_get_odds` | nhl | Market lines by game or date, opening and closing |
| `sportsdatahq_nfl_get_schedule` | nfl | Upcoming games for the next N days or a specific week |
| `sportsdatahq_nfl_get_standings` | nfl | Standings, by season, conference or division |
| `sportsdatahq_nfl_get_odds` | nfl | Market lines by game, date or season, opening and closing |
| `sportsdatahq_nba_get_schedule` | nba | Upcoming games for the next N days, or a date or range |
| `sportsdatahq_nba_get_standings` | nba | Standings, by season, conference or league |
| `sportsdatahq_nba_get_odds` | nba | Market lines by game or date, opening and closing |
| `sportsdatahq_mlb_get_schedule` | mlb | Upcoming games for the next N days, or a date or range |
| `sportsdatahq_mlb_get_standings` | mlb | Standings, by season or league |
| `sportsdatahq_mlb_get_odds` | mlb | Market lines by game or date, opening and closing |
| `sportsdatahq_soccer_get_schedule` | soccer | Upcoming matches for the next N days, or a date or range |
| `sportsdatahq_soccer_get_standings` | soccer | Standings, by season or league |
| `sportsdatahq_soccer_get_odds` | soccer | Market lines by match, date or season, opening and closing |
| `sportsdatahq_tennis_get_schedule` | tennis | Upcoming matches for the next N days, or a date or range |
| `sportsdatahq_tennis_get_rankings` | tennis | Player rankings by season, week or date |
| `sportsdatahq_tennis_get_odds` | tennis | Market lines by match, tournament or date, opening and closing |
| `sportsdatahq_golf_get_schedule` | golf | Upcoming tournaments for the next N days, or a date or range |
| `sportsdatahq_golf_get_winner_odds` | golf | Tournament winner prices for the majors |
| `sportsdatahq_mma_get_schedule` | mma | Upcoming cards for the next N days, or a date or range |
| `sportsdatahq_mma_get_odds` | mma | Market lines by bout, event or date, opening and closing |
| `sportsdatahq_cricket_get_schedule` | cricket | Upcoming matches for the next N days |
| `sportsdatahq_cricket_get_odds` | cricket | Market lines by match, competition or date, opening and closing |

Argument names and enums (for example the `league` variants such as `pwhl` or `mls`) come
from each sport's public `tools/list`. Date range arguments `from` and `to` are exposed
here as `date_from` and `date_to` and sent under their real names.

## Credits

Schedule and standings calls cost 1 to 2 credits. Odds calls are priced per game returned,
so pulling a whole date range or season costs far more than a single game. Where a tool
offers `estimate_only`, pass `true` to see the cost without spending credits. Responses
carry `X-Credits-Used` and `X-Credits-Remaining` headers.

## What is not verified

The argument names were read from the public tool listings and the URL shape was confirmed
with an unauthenticated `401` response. Response bodies were not captured with a key, so
the spec is marked `shapes_verified: false` and the response hints are generic. Treat
documented field names as unverified until a keyed run confirms them.

## Related providers

For single-league keyless data, the official providers here (`nhl`, `nba`, `mlb`) go
deeper on their own sport. SportsDataHQ earns its place when you want one key and one
request shape across nine sports, or the consensus market lines alongside the schedule.
