# UEFA API Documentation

Reference for UEFA's three official public REST services behind [uefa.com](https://www.uefa.com/)
— covering the UEFA Champions League, UEFA Europa League, UEFA Conference League, UEFA Euro,
UEFA Nations League, and UEFA Women's Champions League. No API key, no signup, and not
geo-blocked — all five endpoints across all three hosts were verified live on 2026-12-20.

## Contents

- [Architecture & Authentication](#architecture--authentication)
- [Competition IDs & Season Convention](#competition-ids--season-convention)
- [ID Model & Typical Workflow](#id-model--typical-workflow)
- [Tools](#tools)
- [Response Shapes & Units](#response-shapes--units)
- [Quirks & Gotchas](#quirks--gotchas)
- [Cross-Provider Comparison](#cross-provider-comparison)

## Architecture & Authentication

UEFA splits its public web API across three domain-specific microservices, mirrored by the
provider's three `base_urls` and three tool groups:

| Base Key | Host | Group | Coverage |
|---|---|---|---|
| `matches` | `https://match.uefa.com/v5` | `uefa.matches` | Competition fixtures/results and global live scoreboard |
| `standings` | `https://standings.uefa.com/v1` | `uefa.standings` | League-phase and group-stage tables with qualification labels |
| `stats` | `https://compstats.uefa.com/v1` | `uefa.stats` | Player and team competition stat leaderboards |

No authentication is required (`requires_user_key: false`, `auth: none`). Requests send a
standard browser `User-Agent` and `Accept: application/json`, throttled to `4` requests per
second with retries on `429` and `5xx`.

## Competition IDs & Season Convention

Every parameterised UEFA call takes a numeric `competitionId` and a four-digit `seasonYear`.

### Common `competitionId` values

| `competitionId` | Competition |
|---:|---|
| `1` | UEFA Champions League |
| `14` | UEFA Europa League |
| `2014` | UEFA Conference League |
| `3` | UEFA Euro |
| `2017` | UEFA Nations League |
| `101` | UEFA Women's Champions League |

### `seasonYear` is the **ENDING** calendar year

UEFA labels every split-year European season by the calendar year in which the final is
played:

- `seasonYear=2025` → **2024/25** season (completed)
- `seasonYear=2026` → **2025/26** season
- `seasonYear=2027` → **2026/27** season

This is the **exact opposite** of `premierleague`, `laliga`, and `seriea`, which index
seasons by their starting year (`2025` = 2025/26). Passing `2024` to UEFA expecting 2024/25
silently returns the 2023/24 season instead.

## ID Model & Typical Workflow

All club, national-team, and player identifiers come from UEFA's **FAME** registry
(`idProvider: "FAME"`), serialized as numeric strings (for example `teamId: "50051"` for
Real Madrid, `teamId: "52747"` for Paris Saint-Germain, `playerId: "250076574"` for Kylian
Mbappé).

```
competitionId + seasonYear
  ├─ uefa_standings(competitionId, seasonYear)       → league/group tables + qualificationLabels
  ├─ uefa_matches(competitionId, seasonYear, limit)  → fixtures, scores, kickOffTime, referees, playerEvents
  ├─ uefa_player_rankings(competitionId, seasonYear) → top scorers / assisters / stat leaders + player & team bio
  └─ uefa_team_rankings(competitionId, seasonYear)   → club/nation stat rankings + team metadata
uefa_livescore()                                     → all live UEFA matches across every competition
```

1. **Table & qualification check**: Call `uefa_standings` with `competitionId` and
   `seasonYear`. Under the post-2024/25 Swiss-style League phase format, UCL/UEL/UECL
   return a single-element list containing the 36-club table plus `qualificationLabels`.
2. **Schedule & results**: Call `uefa_matches` with `order="ASC"` (chronological) or
   `order="DESC"` (most recent first) and paginate with `offset`/`limit`.
3. **Live match nights**: Call `uefa_livescore` with no parameters to inspect every in-play
   UEFA fixture across all competitions.
4. **Statistical leaderboards**: Call `uefa_player_rankings` or `uefa_team_rankings` with
   `stats="goals"` (or `assists`, `attempts`, `ball_possession`, `passes_accuracy`, etc.)
   and keep `optionalFields` set so full player/team profiles are inlined.

## Tools

| Tool | Group | Capabilities | Returns |
|---|---|---|---|
| `uefa_matches` | `uefa.matches` | `sport.fixtures_by_date`, `sport.match_score` | Top-level array of match objects (`id`, `homeTeam`, `awayTeam`, `score`, `kickOffTime`, `matchday`, `round`, `competition`, `status`, `referees`, `playerEvents`). |
| `uefa_livescore` | `uefa.matches` | `sport.in_play`, `sport.match_score` | Top-level array of currently live UEFA matches across all competitions (empty `[]` when no match is live). |
| `uefa_standings` | `uefa.standings` | `stats.ladder` | Top-level array of table objects (`group`, `items`, `qualificationLabels`, `round`, `status`). |
| `uefa_player_rankings` | `uefa.stats` | `stats.leaders_season`, `stats.player_season` | Top-level array of ranked players (`idProvider`, `playerId`, `teamId`, `player`, `team`, `statistics[]`). |
| `uefa_team_rankings` | `uefa.stats` | `stats.leaders_season`, `stats.team_season` | Top-level array of ranked clubs/nations (`idProvider`, `teamId`, `team`, `statistics[]`). |

## Response Shapes & Units

- **Top-level arrays everywhere**: Unlike PulseLive or Opta SDP APIs, **none** of the five
  UEFA endpoints wraps results in `{data, pagination}` or `{pageInfo, content}`. Every
  response is a bare JSON list `[...]`.
- **Stringified numbers**: In `uefa_player_rankings` and `uefa_team_rankings`,
  `statistics[].value` arrives as a **string** (e.g. `"23"`), as do `player.age`,
  `player.clubJerseyNumber`, `playerId`, `teamId`, and `group.seasonYear`. Cast stat values
  to `int` or `float` before arithmetic. (`player.height` is an integer in centimetres.)
- **Multi-language stat labels**: Each entry in `statistics[]` includes a `translations.name`
  map (`EN`, `FR`, `DE`, `ES`, `PT`, `IT`, `RU`, `ZH`, `AR`) alongside its machine `name`.

## Quirks & Gotchas

| Quirk | What to watch out for |
|---|---|
| **Ending-year `seasonYear`** | `2025` means 2024/25, NOT 2025/26. Always add 1 to the starting year of a domestic season. |
| **Heavy `uefa_matches` payloads** | Each match object is ~35–40 KB (5 matches ≈ 188 KB) because it embeds multiple logo sizes, `referees`, `playerEvents`, and `relatedMatches`. Keep `limit` small (5–20) and page with `offset`. |
| **`optionalFields` controls hydration** | Dropping `optionalFields=PLAYER,TEAM` on `uefa_player_rankings` (or `TEAM` on `uefa_team_rankings`) strips the nested `player`/`team` objects, leaving bare FAME IDs only. |
| **Empty `uefa_livescore`** | Returning `[]` (2 bytes) is normal and healthy whenever no UEFA match is in play (most days outside Tue–Thu European match nights). |
| **FAME IDs don't match Opta IDs** | UEFA's `idProvider: "FAME"` IDs are unrelated to Opta IDs in `premierleague`, `laliga`, or `seriea`. Join clubs and players across providers using `internationalName` + `countryCode`. |

## Cross-Provider Comparison

- **`stats.ladder`**: `uefa_standings` covers continental European competitions (UCL, UEL,
  UECL, Euro, Nations League), complementing domestic official tables from `premierleague`,
  `laliga`, `seriea`, and `openligadb`.
- **`stats.leaders_season`**: `uefa_player_rankings` and `uefa_team_rankings` answer
  continental player/team leaderboards alongside `pl_player_leaderboard`,
  `laliga_players_stats`, and `seriea_players`.
- **`sport.in_play` & `sport.match_score`**: Pair `uefa_livescore` and `uefa_matches` with
  European club pricing from `pinnacle`, `betfair`, `sportsbet`, or `unibet`, or with
  historical closing-odds backtesting in `footballdatauk`.
