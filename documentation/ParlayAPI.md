# ParlayAPI

Enable `parlayapi.public` to inspect an NBA moneyline sample and check whether an archive contains rows for a specific sport and source. Both tools read public JSON from `https://parlay-api.com`. They require no account or API key.

| Tool | HTTP GET | Capability |
| --- | --- | --- |
| `parlayapi_nba_preview` | `/v1/try/basketball_nba/odds` | `sport.prices` |
| `parlayapi_archive_coverage` | `/v1/historical/coverage?sport_key=…&source=…` | `ref.archive_coverage` |

## Try it

Set `SPORTSDATA_MCP_GROUPS=parlayapi.public` in your MCP client configuration. Ask:

> Show me one NBA moneyline from the public sample. Name the game, bookmaker, team, quoted price and market timestamp when available. If there are no matching quotes, tell me that.

The preview currently limits a request to five events. Use the response's demo notice and remaining allowance before refreshing. A successful empty board is possible. An HTTP error leaves the result unknown.

> For sport_key basketball_nba and source draftkings_an, how many archive rows are there? What are the earliest and latest game dates?

Use `filters_applied` to check the scope and `unavailable_metrics` to interpret missing fields. A date range can contain gaps and result-only rows. [Archive source identifiers and coverage](https://parlay-api.com/historical-coverage).

## Cross-provider comparison

To compare a quote with another provider, match the teams, scheduled time, bookmaker, market and outcome. Show each timestamp. The same event ID or bookmaker spelling may mean something different in another feed. Archive source identifiers can also differ from the preview's bookmaker keys.

A priced player prop needs its own evidence, including the player, period, side, line and price. The moneyline sample and an archive row count cannot establish that coverage. [Player prop evaluation](https://parlay-api.com/player-props-api) · [Public preview](https://parlay-api.com/try) · [Data-use terms](https://parlay-api.com/terms).
