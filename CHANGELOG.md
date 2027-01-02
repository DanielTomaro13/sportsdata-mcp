# Changelog

Notable changes per release. Versions follow [semantic versioning](https://semver.org),
with the caveat that **provider additions are minor bumps** — new tools appear, existing
ones do not change.

Full history is in `git log`; this file covers what a user would notice.

## Unreleased

- Drift fixes, 2027-01-02: ESPN search now sends a default query, LaLiga ships the
  rotated public subscription key, Polymarket trades and holders use Data API v2,
  and Formula E reads the official site HTML after the Pulselive JSON host stopped
  answering. BartTorvik, Palmerbet, PointsBet and UFC are listed as cloud-IP blocks.

## 0.35.0 — 2026-12-30

### Security
- Real-money bet placement now requires explicit user approval by default.
  `SPORTSDATA_REQUIRE_BET_APPROVAL` defaults to on. A placement tool returns
  `approval_required` (or uses MCP elicitation) and does not call the bookmaker
  until the user confirms. Set the env var to `false` to opt out.
- `entain_graphql_call` refuses GraphQL mutations. The tool is annotated
  read-only, and the catalogue includes account mutations that must not run
  through it.
- Unibet coupon tools now send the coupon as the request body. They previously
  wrapped it as `{"body": ...}`, which does not match the verified Kambi contract.

### Added
- Placement, balance and bet-history tools for BetR, PointsBet, Dabble,
  Palmerbet, Picklebet and Betfair. Existing Sportsbet, TAB and Entain account
  reads gained balance / pending / history where those calls were missing.
- SGM and multi placement use the same place tools as singles (`betType`,
  `comboType`, `SameGameMultis`, `SameRaceMulti`). Dabble has a dry-run
  `dabble_validate_bet`. Palmerbet has `palmerbet_srm_price`.
- New providers: Palmerbet and Picklebet (public racing reads plus account
  tools behind user-supplied tokens).

### Stable names for sportsdata-agents
- Approval setting: `SPORTSDATA_REQUIRE_BET_APPROVAL` (default on; only an explicit
  `false` opts out; unrecognised values fail closed).
- Confirm argument on every bet write: `confirmation_token`.
- Status tool: `sportsdata_bet_approval_status`.
- New write tools: `betr_place_bet`, `pointsbet_place_bet`, `dabble_place_bet`,
  `palmerbet_place_bet`, `picklebet_place_bet`, `betfair_place_orders`,
  `betfair_place_bet` (BACK or LAY), `betfair_cancel_orders`.
- Price requests: `dabble_sgm_price`, `palmerbet_sgm_price`, `picklebet_sgm_price`,
  `pointsbet_srm_price`.
- Open-bet and balance aliases the agents gateway looks up, including
  `sportsbet_open_bets`, `tab_open_bets`, `entain_open_bets`, `betr_open_bets`,
  `pointsbet_open_bets`, `dabble_open_bets`, `betfair_balance`, `betfair_open_bets`.
- Cash-out quotes only, where the read path is known: `tab_cashout_offers`,
  `betr_cashout_quote`, `picklebet_cashout_quote`, plus the existing `betfair_cashout`.
  Cash-out execution is not shipped: the write bodies were not captured.
- Existing write tools, unchanged names: `sportsbet_place_bet`, `tab_place_bet`,
  `entain_place_bet`, `unibet_place_bet`.

## 0.34.0 — 2026-12-30

### Fixed
- Path parameters are validated and encoded before they are joined onto provider URLs, and declared enum values are enforced at runtime.

### Added
- **20 new keyless sports data providers (106 tools)** — expanding the catalogue from
  67 to **88 providers (996 tools; 66 keyless in `free`)**:
  - **Exchanges, prediction markets & multi-book odds**:
    - **Matchbook** (`matchbook`, 6 tools) — live back/lay betting exchange sports, navigation,
      events, markets, and runner order books.
    - **Smarkets** (`smarkets`, 6 tools) — betting & prediction exchange events, popular markets,
      contracts, and live basis-point quotes.
    - **Action Network** (`actionnetwork`, 3 tools) — US multi-book odds (DraftKings, FanDuel,
      BetMGM, Caesars, bet365, and more) plus public ticket% and money% betting splits.
    - **SX Bet** (`sxbet`, 6 tools) — on-chain peer-to-peer sports exchange sports, leagues,
      active/popular markets, fixtures, and best odds.
    - **Manifold Markets** (`manifold`, 7 tools) — prediction market discovery, search,
      details, bets, probability history, positions, and topic groups.
  - **Official leagues & federations**:
    - **Official World Golf Ranking** (`owgr`, 1 tool) — first keyless golf provider, live
      world rankings with points and event breakdowns.
    - **World Rugby** (`worldrugby`, 5 tools) — first keyless rugby union provider via
      Pulselive v3 (men's/women's/sevens rankings, events, fixtures, match detail, teams).
    - **UEFA** (`uefa`, 5 tools) — Champions League, Europa League, Conference League, Euro,
      Nations League, and UWCL matches, standings, player/team rankings, and competition info.
    - **PWHL** (`pwhl`, 7 tools) — official Professional Women's Hockey League scores,
      standings, schedules, teams, skaters, goalies, and game summaries.
    - **UFC CloudFront v3 live endpoints** (`ufc_live_event`, `ufc_live_fight`) — added to
      `ufc.events` after `www.ufc.com/jsonapi/*` began redirecting to `/search` in Dec 2026.
  - **Open analytics, expected goals, Statcast, models & fantasy**:
    - **American Soccer Analysis** (`americansocceranalysis`, 12 tools) — MLS, NWSL, and USL
      expected goals (xG), Goals Added (g+), expected passing (xPass), and match/player tables.
    - **StatsBomb Open Data** (`statsbomb`, 5 tools) — Hudl/StatsBomb competitions, matches,
      lineups, event streams with shot xG, and 360 freeze-frames.
    - **Baseball Savant** (`baseballsavant`, 6 tools) — official MLB Statcast expected stats
      (xBA/xSLG/xwOBA), exit velocity/barrels, sprint speed, pitch movement, arm strength,
      and Outs Above Average.
    - **MoneyPuck** (`moneypuck`, 4 tools) — NHL expected goals, Corsi, skaters, goalies,
      lines, and teams by game state.
    - **NFLverse** (`nflverse`, 8 tools) — NFL schedules & Vegas closing lines (1999+),
      rosters, depth charts, injuries, combine measurables, draft picks, trades, and teams.
    - **nfelo** (`nfelo`, 3 tools) — QB-adjusted NFL Elo snapshots, historical Elo/win-prob
      games, and weekly spread/cover projections.
    - **Bart Torvik T-Rank** (`barttorvik`, 3 tools) — NCAA D-I basketball tempo-free ratings,
      Four Factors, and tournament projections.
    - **FantasyCalc** (`fantasycalc`, 1 tool) — crowdsourced NFL dynasty and redraft trade
      values with cross-platform Sleeper/MFL/ESPN player IDs.
    - **TennisMyLife** (`tennismylife`, 3 tools) — first keyless ATP match-by-match stats
      archive (1968–present), ongoing tournaments, and player directory.
  - **Esports & endurance motorsport**:
    - **LoL Esports** (`lolesports`, 6 tools) — official Riot Games League of Legends
      esports leagues, tournaments, schedules, standings, live games, and event details.
    - **OpenWEC** (`openwec`, 9 tools) — WEC, IMSA, ELMS, ALMS, and Le Mans Cup seasons,
      events, sessions, results, lap times, pit stints, standings, and driver search.
- **SportsDataHQ** (`sportsdatahq`, 24 tools, `SPORTSDATAHQ_API_KEY`) — NBA, NFL, MLB,
  NHL, and Tennis schedules, scores, odds, player stats, standings, and rankings via
  `api.sportsdatahq.com`. Contributed by @noahowsh (#31, #32).
- **`search_tools` meta-tool** — read-only keyword search across all registered tools by
  name, summary, description, provider, and capability, returning matching tool names,
  groups, auth status, and capability tags.
- **7 new thematic group presets** — `soccer`, `us-sports`, `rugby`, `tennis`, `cricket`,
  `golf`, and `analytics` (alongside expanded `free`, `all`, `odds`, `racing`, `arb`,
  `fantasy`, `esports`, `backtest`, `official-stats`, and `motorsport`). `list_available_groups`
  now also lists every preset and its description.
- **`--groups` CLI flag on `serve` and `doctor`** — aligns the CLI with `manifest.json`
  and `smithery.yaml`, which pass `--groups` at startup.
- **`nbl_match_boxscore` and `nbl_match_playbyplay`** — one NBL game's box score and full
  play-by-play, from the feed NBL.com's own game centre reads. Both take the match `id`
  from `nbl_schedule`. The feed sends the whole game in ~1.3 MB, so each tool keeps only
  its own part: the box score is ~22 KB, the play-by-play ~300 KB.

### Changed
- **`list_tools_by_capability`** now accepts an optional `provider` filter and returns
  fuzzy `closest_capabilities` suggestions when an unknown capability name is queried.
- **MCP prompts** now cover all racing providers (`entain`, `betfair`, `puntersedge` in
  addition to `tab`, `sportsbet`, `pointsbet`), all fantasy providers (`sleeper`, `fpl`,
  `myfantasyleague`, `yahoo`, `fantasycalc`), and the new betting exchanges and prediction
  markets (`matchbook`, `smarkets`, `sxbet`, `actionnetwork`, `manifold`).
- **Server `instructions`** updated to accurately reflect read-only vs opt-in `.write`
  tools and mention `search_tools`.

### Fixed
- **Account/session groups leaking into `free` and misreporting auth status.** Added
  `required_for_access: true` to account/session auth blocks on `sportsbet`, `tab`,
  `entain`, `unibet`, and `fpl`, and fixed `_provider_auth()` so anonymous/hybrid
  providers are no longer reported as `auth_required: True` in `list_available_groups`.
  `_auth_line` now scopes to each tool's own auth block (including Kalshi RSA keys) and
  joins multi-variable auth requirements with ` + `.
- **`doctor` probe reliability and safety.** Hard-excluded `.write` groups and mutating
  non-GET endpoints, prioritised cacheable GETs over live `never_cache` or `POST` SGM
  pricers (fixing false failures on `sportsbet.cross`, `unibet.sport`, and
  `fanduel.sportsbook`), added zero-param `templated_rest` dispatcher probing, added XML
  support, and allowed `application/octet-stream` CSV downloads from GitHub Releases/S3.
- **Unified HTTP error handling for CSV and XML.** `_decode_csv` and `_decode_xml` now
  share `_guard_status` with JSON decoding so 429/401/403 responses consistently raise
  `RATE_LIMITED`, `AUTH_REQUIRED`, and `BLOCKED`.
- **`coverage` false positives.** `coverage` now validates 2xx JSON/CSV bodies against
  HTML bot-challenge pages and `error_signals` inside HTTP 200 responses, fixes the BYO
  key setup hint, and only prints the AU geo-block footer when relevant.
- **Single-object body parameter defaults.** `_build_body` and `raw_body` now apply
  declared `default:` values via `_value_for`.
- **CLI polish.** `sportsdata-mcp lint` now forwards a single directory path correctly,
  `list-groups` aligns 3-digit tool counts, and `connect` accepts both connector aliases
  (`mfl`) and provider IDs (`myfantasyleague`).
- **Added `dabble` to `.github/drift-known-blocked.txt`** (Cloudflare 403 from non-AU
  runners).
- **`nbl_schedule` returned only 100 matches, and they were the wrong 100.** The feed
  pages at 100 rows and a season is ~200, not in date order. With no limit sent, the
  tool returned the back half of the season, so every game played so far was missing
  from a response that looked complete (measured 29 Sep 2026: 100 rows starting
  14 Nov, against 209 in the season). It now requests the whole season and accepts
  `offset`. Each match is also trimmed to the documented fields; a full season drops
  from ~870 KB to ~150 KB, mostly broadcaster logos and artwork.

## 0.33.0 — 2026-09-28

### Added
- **PuntersEdge** (`puntersedge`, 13 tools) — an Australian and New Zealand racing and
  sports odds aggregator. One call returns every book's price on a race, with best
  win/place/tote per runner, a race-level market percentage (under 100 is a cross-book
  arb), steamers and drifters, results, a canonical AU/NZ venue directory, and a
  **permanent closing-line archive** (`stats.closing_odds`) for CLV and backtesting
  work. Not geo-blocked, unlike most of the Australian books.
  - `puntersedge.demo` (3 tools) needs **no key** and is in `free`.
  - `puntersedge.racing` (7) and `puntersedge.sport` (3) read `PUNTERSEDGE_API_KEY`;
    the free tier is 3,000 credits/month. Their response shapes come from the
    publisher's OpenAPI schema rather than a live response, and are marked unverified.
  - Contributed by @Propertyscout001 on behalf of PuntersEdge (#27).
- **`required_for_access` on auth blocks**, for a provider with both keyless and
  key-only tools. It is separate from `optional`, which only decides whether startup
  fails without the key. A tool on a block that sets it:
  - is left out of `free` when every tool in its group needs the key;
  - tells the model `Auth: needs your own key in <VAR>` rather than "works without a
    key";
  - is SKIPPED by `doctor` when no key is configured, and still FAILS once one is;
  - is not chosen as the `coverage` probe when a keyless endpoint exists.

  No existing provider sets it, so nothing else changes.

## 0.32.1 — 2026-08-31

### Fixed
- **Live racing prices were served from the 60s response cache.** Six racecard endpoints
  now declare `never_cache`: `tab_racing_race`, `pointsbet_racing_race`,
  `sportsbet_racecard`, `entain_racing_racecard`, `dabble_competition_fixtures` and
  `dabble_fixture_details`.

  Measured 2026-08-31: five calls to a live meeting over 12 seconds returned an identical
  body hash in 12-25ms, against 311ms cold — every repeat was the cache. Nothing errored;
  a consumer polling faster than 60s simply received the same numbers, so any work to poll
  faster was silently pointless. Same reasoning `entain_sgm_price` already carried.

  Racing **discovery** endpoints (`tab_racing_meetings`, `pointsbet_racing_meetings`,
  `sportsbet_racing_allracing`, `dabble_active_competitions`) keep the cache deliberately
  — they change per day, not per second, and the hit is worth ~100x on repeat. A test now
  pins both halves of that split.

## 0.32.0 — 2026-08-28

### Fixed

- **Declared parameter defaults never reached the wire.** A `default:` on a query,
  header or body param was decorative: the endpoint handler takes `**kwargs`, so an
  omitted parameter was absent from the dict and skipped by a `value is None` guard.
  Only path params fell back to their default. Falsy defaults (`[]`, `0`, `false`,
  `""`) were exactly the ones lost. Any spec relying on a declared default was
  silently affected — `sportsbet_price_slip` sent no `outcomeGroups` despite
  declaring `default: []`, and the gateway answered "Field is required:
  outcomeGroups". Defaults are now applied consistently for query, header and body.

### Changed

- **Sportsbet: the racing placement contract is documented and verified.** Racing
  bets send **no external ids** — `outcome` is the plain `sportsbet_racecard`
  selection id, with `partDesc: "RACECARD"`. `sportsbet_place_bet`'s existing
  `betItems` description describes sports/SGM bets and does not apply to races;
  following it for a race is refused with an opaque `ClientError` naming no field.
  Proven end to end with a real bet.
- **Sportsbet: three corrections that made placement impossible to get right.**
  `transuniqueid` is a required *header* matching `^[a-f0-9]{29}$` (a dashed UUID is
  rejected) and was undocumented; `x-api-version` must be `3.0.0` for placement and
  `2.0.0` for pricing, and the gateway silently serves an older schema without it;
  `errorDetail` is an enum `^(FIRST|ALL|NONE)$`, so the previously documented default
  of `""` could never have worked (pricing takes `"CONTINUE"`, which placement
  rejects).
- **Sportsbet: `sportsbet_bet_history` returns rows under `betList`, not `bets`.**
  Reading `bets` yields nothing and is indistinguishable from an empty account — a
  false negative when checking whether a placement landed. `PENDING` works and is the
  correct filter for reading back a just-placed bet.
- **Sportsbet: the OAuth password grant is closed.** `password` appears in the
  server's `grant_types_supported`, but `cxp` — the only public client id the site
  exposes — is not authorised for it (`400 unauthorized_client`). The refresh grant
  is the only route, and the refresh token rotates on every use.
### Fixed
- **Live racing prices were served from the 60s response cache.** Six racecard endpoints
  now declare `never_cache`: `tab_racing_race`, `pointsbet_racing_race`,
  `sportsbet_racecard`, `entain_racing_racecard`, `dabble_competition_fixtures` and
  `dabble_fixture_details`.

  Measured 2026-08-31: five calls to a live meeting over 12 seconds returned an identical
  body hash in 12-25ms, against 311ms cold — every repeat was the cache. Nothing errored;
  a consumer polling faster than 60s simply received the same numbers, so any work to poll
  faster was silently pointless. Same reasoning `entain_sgm_price` already carried.

  Racing **discovery** endpoints (`tab_racing_meetings`, `pointsbet_racing_meetings`,
  `sportsbet_racing_allracing`, `dabble_active_competitions`) keep the cache deliberately
  — they change per day, not per second, and the hit is worth ~100x on repeat. A test now
  pins both halves of that split.
ab0c465 (fix: live racing prices were served from the 60s cache)

## 0.31.1 — 2026-08-27

### Fixed
- **Unibet's placement contract was documented wrong in 0.31.0, in four places.** Read off
  a live authenticated request: auth is **`Authorization: Bearer <uuid>`**
  (`UNIBET_ACCESS_TOKEN`), not a session cookie on `.kambicdn.com`; the coupon's
  `operation` is **`"AND"`** and its `type` is **`"BET_BUILDER"`**, not `"COMBINATION"`;
  and `validate.json` **does not echo a price**, so it cannot be used to check drift —
  its reply is `{status: "SUCCESS", validSession, rewardInfo}`.

  How it was wrong is worth recording. The cookie claim was inferred from finding no
  bearer in Unibet's storage plus the `player/` path segment, and never checked against
  the request — because the capture recorder redacted every header matching
  `authorization|cookie|token` to a length, blanking the one field that would have
  settled it. The clue that should have caught it: Kambi is a cross-origin host, and a
  browser does not send cookies there by default. The `operation`/`type` strings were
  guesses that read as observations.

  Nothing was placed against the wrong contract; it was caught while setting up a
  supervised first placement. `allowOddsChange`/`requestId`/`channel` were also guessed
  and do not appear on the verified request.

## 0.31.0 — 2026-08-27

### Added
- **Sportsbet account tools — the first surface in this catalogue that can move money.**
  `sportsbet_price_slip` (the authoritative price), `sportsbet_place_bet` (the write, alone
  in `sportsbet.write`) and `sportsbet_bet_history` (read-back). Captured live by watching
  a real bet being placed; the agent did not place it and does not place them.

  Placement takes an **asserted price, not a quote id** — `priceNum`/`priceDen` in the
  payload, the same shape as BetR's `FixedWin` — so pricing immediately beforehand is not
  an optimisation but the only way to bet at a number the book is offering. It answers
  **202 Accepted**, not 201, so a success response is not a placed bet and read-back is
  mandatory. And a retry is a second real bet, so placements are never retried.

  A same game multi here is `betType: "SGL"` with ONE leg and several `parts`, the combined
  price replicated onto every part.
- **Public OAuth clients.** `client_id_env` and `client_secret_env` are now optional, and
  absent credentials are OMITTED from the token form rather than sent empty — posting
  `client_id=""` is a different request from posting no `client_id`, and some servers
  reject the former. Sportsbet's CIAM is a public client: `none` appears in its
  `token_endpoint_auth_methods_supported`, and the refresh token is the entire credential.

- **TAB account tools** — `tab_price_slip` and `tab_place_bet`, the second book that can
  move money and the better-designed one. Captured live from real bets (a single and a
  same game multi, both 201).

  Two properties make TAB materially safer to automate than Sportsbet. A **`decoToken`**
  issued by the enquiry BINDS each leg to a price TAB actually quoted, where Sportsbet
  takes a price the client asserts with nothing tying it to a real quote. And
  **`transactionId` is an idempotency key**, so a timed-out placement can be asked about by
  resending the same id — Sportsbet's placement can never be retried at all. Placement is
  also synchronous (201 Created, not 202 Accepted).

  A 201 is still not automatically success: there is a top-level `errors` array and a
  per-bet one, and a populated per-bet array on a 201 is a bet that did not go on.

  Placement lives on a **different host** (`webapi.tab.com.au`) from everything else in the
  spec, and the account tier is **Auth0** at `login.tab.com.au` — a public client, so the
  refresh token is the whole credential. That is a second, separate identity system from
  the existing `oauth` data tier, and the two must not be conflated.

- **`entain_place_bet`** — Ladbrokes/Neds, the third book that can bet. Captured live from
  real bets (a single and a three-leg SGM, both HTTP 200 `status: "accepted"`).

  Entain reports **more** about what happened than either other book and offers **less** to
  recover with. `accepted_stake` states the stake actually taken — a book may take less
  than asked, which on a limited account is normal rather than an error — and `placed_odds`
  states the price actually struck, so drift is visible from the placement response alone.
  But **HTTP 200 is not the verdict**; `status` is. And `transaction_id` is *returned*, not
  sent: a receipt, not an idempotency key, so unlike TAB a timed-out placement cannot be
  asked about and must never be retried.

  A same game multi is several `legs` plus a `prices` object keyed by **event id** carrying
  the combined price; a single carries no `prices` block at all. Leg ids are the same
  `market_id`/`entrant_id` the pricer uses, so one resolution serves both.

  Auth: Entain keeps its OIDC tokens in **plain, non-HttpOnly cookies**
  (`web-frontend:token:refreshToken` among them), scope `["openid","offline_access"]`, and
  a one-hour access token whose expiry is published in a cookie. That makes it the easiest
  of the three to connect — the existing cookie-reading machinery takes it as-is.

  The token ENDPOINT is on a **separate auth host**, which is why every guess against the
  data host returned go-micro's "none available": `authentication.neds.com/auth/token`,
  derived from the live site's `window.__config` (public client `web-frontend`, ORY Hydra,
  refresh grant). It is **not round-tripped** — the auth host sits behind Kasada, which
  drops both server-side curl and scripted browser fetch, so a bogus-token probe could not
  be executed. Host, base, suffix, client and grant are config-confirmed; the exact path
  and the Kasada requirement are the residual unknowns, and both are flagged in the spec
  and by a test.

- **Unibet placement — `unibet_place_bet` and `unibet_validate_coupon`**, the fourth book
  that can bet, and the one that shares none of the others' shapes. Captured live from a
  real two-leg same game multi.

  Unibet runs on **Kambi**, so this is Kambi's Player API rather than Unibet's own:
  `POST …kambicdn.com/player/api/v2019/ubau/coupon.json` to place, and
  `coupon/validate.json` to check first. The `player/` segment marks the authenticated
  surface, against the anonymous `offering/` feed the pricers already read.

  **Validation is anonymous** — verified: `validate.json` answered 400, not 401,
  cross-origin with no session cookie — so the pre-placement go/no-go needs no login at
  all. Only the placement itself does.

  A same game multi is **one `couponRow`** whose `group.groups[]` nests the legs, priced
  by the row's `odds` in **Kambi thousandths** (`3400` is 3.40, the same scaling
  `unibet_sgm_price` returns); the stake lives separately in `bets[]`. `allowOddsChange`
  is a per-request drift policy.

  Auth is **`Authorization: Bearer <uuid>`** from `UNIBET_ACCESS_TOKEN`. The request shape is verbatim from a successful placement, but a
  **headless** placement has not been round-tripped, so the stored credential is unproven
  and the spec says so. On rejection Kambi uses a `{status, message}` envelope; as with
  Entain, HTTP 200 is not the verdict.

### Fixed
- **An optional OAuth tier was gated on the wrong env var.** The "is this configured?"
  check read `client_id_env`, which a public client never has — so an optional public tier
  would have gone permanently anonymous, and silently, because optional tiers do not raise.
  The gate is now chosen by grant: `refresh_token` gates on the refresh token,
  `password` on the username.


### Added
- **`betr_sgm_price`** — the fourth Australian book that will price a same game multi you
  choose, joining `sportsbet_sgm_price`, `tab_sgm_price` and `pointsbet_sgm_price`.
  Verified live with the correlation adjustment running both ways: Bulldogs (1.95) with
  Under 139.5 (6.25) prices 11.00 against a naive 12.19, while the same 1.95 with Under
  201.5 (1.10) prices 2.25 against a naive 2.145.

  BetR is the best-behaved of the four on redundancy — it *refuses* a leg another leg
  implies rather than silently dropping it — and the worst on everything else. It takes a
  `FixedWin` from the client and uses it as a FLOOR on the answer, so sending 99.0 returns
  `{Price: 99.0, ErrorNo: 0}`: a fabricated quote reported as a clean success. The spec
  does not expose the field. `MarketType` is likewise required but unvalidated — dropping
  it turns a correct 2.20 into 21. Both are documented at the parameter, not just in the
  provider page.

- **Dabble was surveyed and deliberately got no SGM tool.** It sells same game multis and
  the fixture payload carries the machinery around them — `isSgmAllowed` marks the eligible
  legs, and every fixture declares an SGM market group that `marketGroupMappings` never
  fills — but Dabble has no web betting UI, so the browser capture that solved the other
  four books has nothing to drive. ~40 candidate routes were probed against a clean 404
  baseline; all 404. Documented in `documentation/Dabble.md` and
  `docs/SGM-AND-PLACEMENT-SCOPE.md`, including the one request worth saving if the app's
  traffic is ever captured. This is a gap in what can be OBSERVED, unlike Pinnacle, which
  simply does not sell the product.

- **`unibet_sgm_price`** — the fifth and best-behaved book. Unibet runs on Kambi, so this
  is Kambi's `onDemandPricing`, and it is the only pricer of the five that is a plain GET,
  the only one that echoes back the exact legs it priced (`selectedOutcomeIds`), and the
  only one that refuses with a real HTTP 400 and a typed body instead of a 200 carrying a
  zero. Verified live: Bulldogs head-to-head (1.92) with Over 170.5 (1.88) prices 3.40
  against a naive 3.6096.

  It also has the loudest wrong answer in the catalogue: **Kambi reports odds in
  thousandths**, so `decimal: 3400` is 3.40. A comparator that misses this reports one book
  at 1000x the others. Two more, both pinned: 1001.0 is a payout ceiling rather than a
  price (six through fourteen legs all returned exactly it), and `combinableOutcomeIds` is
  bet-builder ELIGIBILITY, not compatibility with what you have already picked. The
  endpoint declares `response_pick` because the upstream repeats the event's whole
  bet-offer book — 647 KB of a 610 KB response — which `event_betoffer` already serves.
- **`tests/unit/test_sgm_comparator.py`** — the six pricers pinned as a SET: that they
  exist, that they stay findable by one capability query, that no POST among them loses
  `read_only`, that every hint still states the price is not the product and says when it
  was verified, and that each book declares an `error_signals` rule exactly when it fakes a
  price on refusal. Each book's own file pins its own traps; nothing else was checking that
  the five still work together, which is the whole reason for building them.

- **`entain_sgm_price`** — the sixth and last Australian book, completing the set. Not a
  GraphQL operation despite Entain's persisted-query registry already carrying
  `SportingEventPopularSameGameMultis`; the pricer is on the plain REST gateway, and its
  envelope is a map keyed by event id, so several events price in one call. Verified live:
  Melbourne (2.15) with Over 173.5 (1.88) prices 3.70 against a naive 4.042.

  Entain has the best refusal in the catalogue and the worst hole. `conflicting_selections`
  names the exact clashing pair, where other books manage a sentence — but of the 41
  exactly-two-entrant SGM-available markets on the verified event, **five priced their
  mutually exclusive pair as `available: true`, at 70 to 146**: Match Betting and all four
  Quarter Match Betting markets. A bet that cannot win, priced at 146.51, is
  indistinguishable from a longshot with enormous edge, which is exactly what an automated
  screener hunts for. Two client-side defences are documented, since nothing in the payload
  marks exclusivity — honour `same_game_multi_available` (the pricer ignores its own flag:
  12 of 14 unavailable markets priced anyway), and never combine two legs from the same
  `market_id`. `num_winners` was tried as an exclusivity signal and rejected; that is
  written down too.
  Prices are also fractional with **decimal = numerator/denominator + 1** — the quiet
  mirror of Unibet's thousandths, since forgetting it makes the book merely look worse than
  it is rather than raising an alarm.

  With this, every Australian book in the catalogue has been surveyed: six price a
  combination you choose, Pinnacle needs nothing built because its parlay price is the
  product of its legs, and Dabble is blocked on observation. See
  `docs/SGM-AND-PLACEMENT-SCOPE.md` for the four rules a cross-book comparator has to
  carry, each traceable to a specific book's behaviour.

### Fixed
- **A test that failed only if the suite crossed UTC midnight.** `test_date_tokens.py`
  captured `TODAY` at import and compared it against dates `dates.render()` computed at
  call time, so a run starting at 23:37 UTC and asserting at 00:06 failed eight
  assertions — which is exactly what CI did on 2026-08-27. The clock is now pinned through
  the existing `dates._today` seam, removing the race rather than narrowing it. The two
  assertions that genuinely need a real clock keep one: the UTC-not-local check samples
  either side of the call and accepts either date, and the stale-example scan measures
  against the real date because a pinned one would grow silently weaker as it drifted.

- **FanDuel's Same Game Parlay markets are now discoverable** — `sgmMarket` on each market
  is the per-leg eligibility flag (26 of 44 on a verified MLB game) and
  `layout.tabs[].isSameGameMulti` marks the SGP tab. Both were undocumented; `event_page`
  now describes them, including that `tab` takes a NUMERIC id that is per event rather than
  global, and that a name like `tab=sgp` is silently ignored rather than rejected.
  `fanduel_sb_call` gains `sport.same_game_multi` for surfacing those markets — the same
  basis as `dabble_fixture_details` and `unibet_kambi_call`.

- **`fanduel_sgp_price`** — the seventh pricer, and the first found by traffic capture
  rather than probing. Verified live and unauthenticated: legs at 2.02 and 1.87 price as a
  parlay at 3.41275716 against a naive 3.7765, a 9.6% correlation charge.

  Probing could never have found it — the pricer is on `sib.nj.sportsbook.fanduel.com`,
  a host reached from none of the ~35 candidate routes, three hosts, ten parameter
  variations and every tab id that were tried first. **`_ak` is the load-bearing detail**:
  without that static public web key the call still returns 200 and prices the SINGLES
  while silently omitting the same-game combination. Three more silent traps are pinned —
  `betRunners[].runner` is doubly nested and binds to nothing if flattened, a two-leg
  request returns THREE combinations of which only `isSGM: true` is the parlay, and
  `averageOdds` is a rounded display value next to the exact `winAvgOdds.trueOdds`.

  **It runs on FanDuel's betslip service**, the only pricer here that does, so every
  combination carries a `betReference` placement token. `response_fields` strips it along
  with the stake ceilings and bonus-wallet fields: the tool is read-only by construction,
  not by luck, and `test_sgm_comparator.py` now asserts that any betslip-backed pricer
  must strip its token. That narrows an earlier position — placement-adjacent endpoints
  were skipped outright when Unibet's `coupon/validate.json` was passed over, but that cost
  nothing because Unibet has a clean read-only pricer. Here it would have cost the price
  entirely.

### Changed
- **A 200-with-an-error-body now finds its message whatever the vendor calls it.** The
  detail lookup was lowercase-only, so BetR's `Message` was invisible and "Same Game Multi
  must have at least two legs" would have reached the caller as a bare error number.
  `reason` / `message` / `errormessage` are matched case-insensitively now, in that
  priority order rather than in whatever order the provider serialised.

## 0.30.0 — 2026-08-27

### Added
- **Every tool now declares what question it answers.** 173 tools carried no
  `capabilities` key at all — not waived, never considered — and since a capability tag
  is how tools are discovered across providers, those were unreachable rather than
  merely deprioritised. All 829 now carry a tag or an explicit `capabilities: []` with a
  comment saying why nothing fits, and a test makes omitting the key a build failure, so
  the decision gets made when a tool is written. `list_tools_by_capability` covers the
  catalogue for the first time.
- **Ten capability tags** for questions that had none: `ref.rounds`, `ref.officials`,
  `sport.lineups`, `sport.awards`, `sport.cash_out`, `racing.form_guide`, `racing.pools`,
  `racing.price_history`, `racing.track_conditions`, `content.photo`. Chosen on
  substitutability — a tag means "these tools answer the same question", so provider
  plumbing (navigation, CMS copy, a provider's own id decoders, one book's editorial
  tips) is deliberately left untagged rather than grouped by topic.

- **Same game multi pricing at three Australian books** — `sportsbet_sgm_price`,
  `tab_sgm_price` and `pointsbet_sgm_price`. Each takes legs you choose from one event and
  returns the book's own correlation-adjusted price for the combination, unauthenticated.
  This is the number you cannot compute: on a verified AFL fixture, Bulldogs head-to-head
  (1.96) with Bulldogs +1.5 (1.90) multiplies to 3.724 and prices at **1.96** on PointsBet,
  because a win already implies the line. Anything that multiplies legs is wrong by tens of
  percent. Pinnacle was surveyed too and deliberately got no tool: it prices a parlay as
  the product of its legs, which makes it the fair-value benchmark rather than an SGM
  venue. See `docs/SGM-AND-PLACEMENT-SCOPE.md`.
- **Dotted wire names on body params.** `api_name: clientDetails.jurisdiction` nests a
  scalar into an envelope, so TAB's pricer can take one string instead of making the caller
  hand-build the whole body. It has to be the wire name — a dot cannot be a Python
  parameter name.

### Changed
- **`racing.form_guide` retags three tools** that sat on `racing.race_card`. A card says
  who is in the race at what price; a form guide says how each runner has been going —
  different questions, so different tags.
- **A 200-with-an-error-body now names what failed, not just that it failed.** The error
  detail took `message` alone, so PointsBet's "Selection Suspended" arrived without saying
  which of ten selections was suspended — a recoverable failure reaching the caller as a
  dead end. Non-empty sibling collections (`invalidSelections`) are now appended. Scalars
  are deliberately excluded: PointsBet's refusals carry `price: 0`, and that is the one
  value that must never be repeated back as though it were a quote.

### Fixed
- README's catalogue totals were stale (801 tools / 63 providers against an actual
  829 / 64).

## 0.29.0 — 2026-08-24

### Added
- **`sleeper_players`** — the player id → name table, which nothing else in Sleeper's
  surface provides. This reverses an earlier decision to keep it out; that decision held
  that "draft picks and trending players cover player identity instead", and they do not.
  Draft picks carry names, but a ROSTER and the TRENDING list — the two things read every
  week — are bare ids. An agent could see 148,925 leagues add player 13602 and have no
  way to say who that was.
- **Nested field projection.** `response_fields` now accepts dotted paths
  (`team.abbrev`, `player_stats.price`), applied per item when the value is a list.
  Flat-only picking could not reach the fields that matter on the fattest feeds:
  SuperCoach ships 812 players with 124 stat fields each — 2.7 MB, of which four fields
  are useful. Asking for both a key and a leaf beneath it keeps the whole key, because
  narrowing it would discard data the spec asked for by name.
- **`response_map`** — declares that a body is a map of ROWS keyed by id, so
  `response_fields` applies to every value. Explicit rather than inferred: a table keyed
  by player id and an object with named sections are indistinguishable from outside, and
  projecting the second would be silent data loss. Sleeper's table needs it — without it
  the projection is a no-op and the tool ships 14.6 MB instead of 1.1 MB.

## 0.28.1 — 2026-08-24

### Fixed
- **CI: an invented capability slug.** `mfl_live_scoring` declared `sport.live_scores`,
  which is not in `_capabilities.yaml`. Caught by the spec-lint step — a *separate* CI
  step from pytest, so a green local suite said nothing about it. A test now lints the
  specs that actually ship, so this class of mistake fails on the machine that made it
  rather than eight minutes into CI.
- **Nightly drift: MFL read examples named a league that does not exist.** The drift
  check probes each group's first example, and MFL answers a bad league id with HTTP 200
  and an error body — so a placeholder was not "unprobeable", it was a guaranteed red
  that trains everyone to ignore the check. The read examples now name a real public
  league, which makes the probe mean something: if MFL's shapes move, drift says so.
  Write examples keep a placeholder deliberately — a documented write example should not
  point at a live team.
- **MFL rate limit lowered to 1 rps / burst 2.** It drops the connection rather than
  returning 429: four probes in three seconds produced "Server disconnected without
  sending a response", which reads as drift and is really just impatience.

## 0.28.0 — 2026-08-22

### Added
- **MyFantasyLeague** (`myfantasyleague`) — 20 tools, **6 of them writes**, and the first
  fantasy write contract in this catalogue that is *documented by the vendor* rather than
  transcribed from minified JavaScript. Reads cover the league, rosters, free agents,
  standings, schedule, league-scored player points, projections and live scoring; writes
  cover lineups, immediate add/drops, waiver claims, blind bids, injured reserve and trade
  responses. `myfantasyleague.write` is reachable only by exact group name.
- **`response_format: xml`** on the engine. MFL's `/import` endpoints answer XML even when
  asked for JSON, and answer HTTP 200 whether a write succeeded or failed — so without a
  decoder an ordinary rejection surfaced as "the body did not parse", and a success looked
  identical to it. XML decodes to the same shape the provider's own JSON mode produces, so
  one `error_signals` rule covers both. Repeated child tags always collapse to a list, so a
  one-row document and a many-row document never differ in shape.
- `sportsdata-mcp connect mfl`.

### Fixed
- **`connect` called any HTTP 200 a working credential.** Each provider disagrees about
  what a failure looks like, and the FPL-shaped check passed every MFL cookie. Verification
  is now per connector, and a test asserts that any connector with a `verify_url` has one —
  MFL in particular says no by returning `{"leagues": {}}`: 200, no error field, and
  indistinguishable from success unless you decide what you meant by it.

## 0.27.3 — 2026-08-22

### Fixed
- **A refresh diff crashed on a newly-added GraphQL operation.** `HashChange.old` was
  typed `str` but holds `op.sha256`, which is legitimately `None` for an operation that
  never carried a hash — and the CLI printed `c.old[:8]`, so the first refresh after
  adding one died with `TypeError: 'NoneType' object is not subscriptable`, at exactly
  the moment it had something useful to report.
- **A `None` hash was subscripted while RAISING `PersistedQueryNotFoundError`**, turning
  a clear "run refresh-hashes" message into a traceback pointing at the wrong thing.
- `serve_http` now rejects an unknown transport by name. It is importable, so the CLI's
  own `click.Choice` was not the only way in, and an unknown string surfaced as an error
  from deep inside FastMCP.

### Changed
- **mypy is now a CI gate**, and the tree is clean. It found both crashes above. Several
  `type: ignore` comments named error codes mypy was not raising, so they silenced
  nothing while implying the code had been checked; those are now real narrowing.
  `types-PyYAML` and `mypy` join the dev extra.

## 0.27.2 — 2026-08-21

### Added
- **ESPN Fantasy writes** (`espnfantasy.write`): `espnfantasy_set_lineup` and
  `espnfantasy_add_drop`. Reachable only by exact group name, never by `*`, `all`, a
  preset or `espnfantasy.*`. The contract was transcribed from ESPN's own public JS
  bundle and is documented in `documentation/ESPNFantasy.md`; both carry
  `shapes_verified: false` until a live 200 confirms them.
- `shapes_verified` is now settable **per endpoint**. ESPN's 27 reads are confirmed
  against live responses while its 2 writes are not, and flipping the provider flag would
  have put an "unverified" warning on 27 good tools to be honest about 2.

### Fixed
- **`connect` read only Chrome's `Default` profile.** For anyone with a work and a
  personal profile that is the wrong one, and the failure was indistinguishable from
  being logged out — "nothing found (…or not logged in)" while the cookie sat in
  `Profile 1`. Every profile is now searched, largest first, and a partial hit in one is
  never merged with a partial hit in another.
- **`connect espnfantasy` saved to an env var nothing reads** (`ESPN_S2` vs the spec's
  `ESPN_FANTASY_COOKIE`). It reported success and every private-league call carried on
  401'ing. A test now asserts every connector targets an env var its provider reads.
- **The response-size cap measured the raw body, before projection.** Endpoints exist
  specifically to shrink a large payload; four FPL tools served from a 1.4MB
  bootstrap-static were rejected for the size of what they were about to discard. The
  projected result is now what the cap measures.

## 0.27.0 — 2026-08-17

### Fixed (security)

- **The OAuth refresh token was the one credential the log redaction missed.** Several
  providers authenticate in the URL and `httpx` logs the composed URL, so `redact.py`
  scrubs known secrets from every log record. It built its list from a hand-written set
  of five auth attributes and omitted the sixth — `refresh_token_env`. The refresh token
  is the durable credential (it mints access tokens roughly hourly, forever) and is the
  value most likely to appear in a log, so the one worth protecting most was the only one
  unprotected. It now derives from `spec.AUTH_ENV_ATTRS`, and a test asserts redaction
  covers **every** env var **every** provider declares — this was the third time a
  hand-written copy of that list was wrong, and the last time it can be.

### Added

- **`yahoo` — Yahoo Fantasy Sports, 24 tools, the only fantasy platform with a
  SANCTIONED write API.** Discovery, league/team/player reads, standings, scoreboards
  with projected points, transactions with winning FAAB bids, drafts, ownership — plus
  officially supported `yahoo_set_lineup` (PUT), `yahoo_add_drop` and
  `yahoo_propose_trade`.

  **Access is approval-gated** — apply at `sports.yahoo.com/developer`. Self-registration
  does not grant the scope (verified: `fspt-w` → `invalid_scope` on two separately
  registered apps), so the provider is complete but inert until Yahoo approves an
  application. `scripts/yahoo-oauth-setup.py` walks the OAuth dance and preflights that
  check in one request.

- **Write tools are opt-in by exact name.** A `.write` group is never enabled by `*`, by
  a preset, or even by a provider glob like `yahoo.*` — "enable everything" must not
  quietly mean "and you may change my team".

- **Honest tool annotations.** `readOnlyHint` is a promise a client acts on, and every
  tool claimed it unconditionally — so the first write tool inherited a claim that it
  changes nothing. Annotations now derive from the endpoint, with a `read_only` override
  for the POSTs that only read (FanDuel's promotions endpoint, and GraphQL queries,
  which travel by POST).

- **Raw request bodies** (`request_body_format: raw`) — Yahoo's writes accept XML only,
  and a dict-to-XML serialiser would bake one provider's document shape into shared code.

## 0.26.0 — 2026-08-13

### Added

- **`fpl` — Fantasy Premier League's official API, keyless, 16 tools.** The world's
  most-played fantasy game (4,085,510 registered squads), public except for your own
  squad: every player with price/form/ownership/xG, one player's full gameweek history,
  clubs with strength ratings, all 38 gameweek **deadlines**, fixtures with difficulty
  ratings, live per-player scoring with point-by-point `explain`, dream teams, official
  set-piece takers, any manager's squad and picks, classic and H2H leagues, and — with
  your own session cookie — `fpl_my_team` for `selling_price`, free transfers and chip
  availability.

- **Reductive response projection** (`response_pick`, `response_fields`) — the engine's
  second declared exception to passthrough after `classify`, and the first that
  *removes*. It exists because FPL returns one 1.37 MB blob holding six unrelated
  datasets, of which the player rows alone are **~362,000 tokens** — more than any
  context window holds, with no server-side field selection and no narrower route. Four
  tools now hit that URL and return one slice each; `fpl_players` lands at ~58k tokens.
  Nothing is invented, renamed or coerced — only removed, and only where an endpoint
  declares it.

## 0.25.1 — 2026-08-11

### Fixed

- **`ufc_rankings` exposed a filter that silently returned nothing.** Like the other
  custom-entity collections on ufc.com, `athlete_ranking` answers
  `filter[fightmetric_id]` with 0 rows rather than an error — so asking for one fighter's
  ranking reported "not ranked" for a ranked fighter. The parameter is gone.

  The test meant to prevent exactly this listed the two tools it knew about and missed
  the third. It now derives the rule from the endpoint path — every non-`/node/`
  collection is checked — because a rule that has to be remembered for each new endpoint
  is not a rule.

## 0.25.0 — 2026-08-11

### Added

- **`ufc` — the official ufc.com JSON:API, keyless, 9 tools.** Events with per-segment
  card times and venue, full fight cards, bouts back to UFC 1, fighter profiles,
  divisional rankings, the single-round record book, and — the reason it exists — the
  **complete FightMetric career statistics table**: significant strikes split by
  position (standing/clinch/ground) *and* target (head/body/leg), takedowns landed,
  attempted, accuracy and defence, submission and knockdown averages, strikes landed and
  absorbed per minute, and career records by finish method.

  This is the same dataset ufcstats.com publishes, with the same `fightmetric_id`
  identifiers — obtained officially rather than by scraping. **ufcstats.com itself was
  ruled out**: it serves a JavaScript proof-of-work bot challenge with `noindex` and zero
  data rows in the HTML, so reading it would mean building bot-detection evasion.

  Two traps documented and designed around. Filtering works on `node/*` resources but
  **silently returns 0 rows** on the stat collections — even for an id on page 1 — so
  those parameters are not exposed at all, and a test forbids re-adding them; use
  `ufc_athlete` for one fighter and sorting for leaderboards. And `takedown_acuracy` is
  misspelled upstream, so spelling it correctly returns nothing.

  Rate-limited to 0.5 rps because `robots.txt` asks for `crawl-delay: 15` — a courtesy,
  pinned by a test.

### Fixed

- **Presence-mode error signals raised on a successful call when a provider quoted its
  status code.** iSportsAPI signals success with `code: 0`, and Python calls the STRING
  `"0"` truthy — so a provider switching from `0` to `"0"` would have had every good call
  reported as an error. Numeric-zero strings now read as success; a non-zero code still
  raises whether it arrives as a number or a string.
- **Telemetry's feedback list was unbounded.** Per-tool counters are capped by the tool
  count, but `sportsdata_feedback` is free text a caller can send any number of times: a
  long-running HTTP deployment would grow forever and eventually POST a multi-megabyte
  payload (5,000 notes measured at 2.96 MB). Capped at the most recent 200.

## 0.24.1 — 2026-08-11

Quality of the tool definitions themselves, prompted by an external MCP directory
scoring the server and reporting "0% schema parameter coverage".

### Fixed

- **Every parameter description was being dropped from the JSON schema.** FastMCP
  derives each tool's schema from Python annotations, so a bare `int` produced
  `{"type": "integer"}` and the `description:` written in every spec never reached the
  model — the documentation this project maintains most carefully was invisible to its
  only real reader. Parameters now carry `Annotated[T, Field(description=...)]`, so
  descriptions **and** enums land in the schema. Coverage went **0% → 100%** (1,878 of
  1,878), which also required documenting 64 AFL parameters that genuinely had none and
  the dispatcher/meta tools whose parameters are defined in Python rather than YAML.

### Added

- **Tools state their auth requirement**: `Auth: none needed.` /
  `Auth: needs your own key in API_TENNIS_KEY.` An agent that knows a call needs a key
  can say so instead of retrying.
- **Server `instructions`** explaining how to choose between overlapping providers, said
  once rather than repeated on 758 tool descriptions — inlining it cost ~12k tokens a
  session to say the same thing 758 times. Specific alternatives are still named on the
  45 tools where the list is short enough to be the answer.

## 0.24.0 — 2026-08-11

**32 new providers (28 → 60) and 753 tools.** The largest release so far: a complete
bring-your-own-key tier, fifteen new keyless providers, four engine features, and a
drift check that no longer lies in either direction.

### Added

- **17 bring-your-own-key providers** in a new opt-in tier, excluded from the `free`
  preset and from the defaults. `apisports` (10 sports on one key, and the only rugby
  union here), `theoddsapi`, `oddsapiio` (274 bookmakers, 34 sports),
  `sportsgameodds` (player props with stable market ids), `sportsdataio` (DFS salaries
  and projections), `sportmonks`, `cfbd`, `footballdataorg`, `balldontlie`,
  `pandascore`, `apitennis` (ATP and ITF), `cricketdata`, `mysportsfeeds`,
  `isportsapi` (Asian handicap), `highlightly` (highlight video), `entitysport`
  (ball-by-ball cricket), `golfcourseapi`.
- **15 keyless providers**: `squiggle`, `nhl`, `sleeper`, `jolpicaf1`, `lichess`,
  `chesscom`, `opendota`, `openligadb`, `euroleague`, `ncaa`, `motogp`, `formulae`,
  `nascar`, `footballdatauk`, `espnfantasy`.
- **`error_signals`** — a provider may declare which response fields mean "this HTTP 200
  is actually an error". Four providers need it: `apitennis` (`error: "1"`),
  `cricketdata` (`status: "failure"`), `isportsapi` (non-zero `code`) and `apisports`
  (a populated `errors` object). Without it a blown quota or a bad key reaches the model
  as data — `apisports` in particular answers an exhausted daily quota with `200`, a
  populated `errors`, and an **empty `response`**, which reads as "no games today".
- **`static_basic` auth** for HTTP Basic providers, so nobody has to base64-encode a
  credential pair by hand.
- **Group presets and selector syntax**: `free`, `all`, `racing`, `arb`, `fantasy`,
  `au-books`, `official-stats`, `motorsport`, `esports`; provider globs (`espn.*`), bare
  provider ids, and exclusions (`all,-twitter`).
- **MCP prompts** — six curated workflows, each gated on the providers actually enabled.
- **HTTP/SSE transport** (`serve --transport http|sse`) with a health endpoint, for
  remote clients and hosting.
- **Tool annotations** (`readOnlyHint`, `idempotentHint`, `openWorldHint`) on every tool.
- **Short-lived GET cache**, keyed to include the auth key so no response crosses tiers.
- **`response_format: csv`** for datasets published only as CSV downloads
  (`footballdatauk`); the model still receives JSON.
- **`shapes_verified`** — providers we could not probe are flagged, and every one of
  their tool descriptions tells the model to inspect the payload rather than trust the
  documented shape.
- `manifest.json` (Claude Desktop extension) and `smithery.yaml`, both defaulting to the
  `free` preset so an empty configuration is a working install.
- **Relative date tokens** (`{{today}}`, `{{today+N}}`) in spec examples, rendered as a
  real date when probing and as `<today>` in tool descriptions, so neither can rot.
- **`sportsdata-mcp stats`** and the `sportsdata_session_stats` tool: per-tool call
  counts, error rates and empty-result counts, recorded locally and never transmitted.
- **`sportsdata_feedback`** for reporting a wrong or useless answer.
- **Opt-in telemetry** — off by default, needing two explicit acts, with tool arguments
  structurally impossible to record. See [docs/TELEMETRY.md](docs/TELEMETRY.md).
- **`scripts/metrics.py`** — adoption figures from PyPI and GitHub, touching no user.

### Fixed

- The `free` preset silently became a lie when the BYO tier landed — new providers join
  `*` automatically. It is now **computed** from `requires_user_key` rather than listed,
  with a test that derives the expected set independently.
- `espn.*` matched nothing: only a bare `*` was treated as a wildcard, so a glob resolved
  to an empty tool set and `doctor` exited 0 having probed nothing.
- The racing prompt gate matched `*.racing` group names, which quietly swept in MotoGP,
  Formula E and NASCAR when those landed.
- ESPN began 403ing any `Mozilla/…` User-Agent; the client now identifies itself
  honestly.
- `doctor` reported SKIP rather than FAIL for providers with no auth configured.
- `server.json` advertised "~500 tools, 28 providers" at version 0.22.1 while the package
  was 0.23.1 with far more of both. Version lockstep and count accuracy are now tested.
- **Credential leak in verbose mode.** `sportsdata-mcp -v` printed API keys: seven
  providers authenticate with a query parameter, and httpx logs the fully-composed URL.
  A redaction filter now scrubs known secrets from every log record, whichever library
  emitted it.
- **The drift check was wrong in both directions.** It reported ✓ passed for three
  providers that were returning auth errors inside HTTP 200 (doctor never applied
  `error_signals`), failed 13 healthy BYO providers for correctly refusing an
  unauthenticated probe, and called `footballdatauk`'s CSV a bot challenge.
- **Ten spec examples had hardcoded dates** that providers now reject — Sportsbet answers
  a five-week-old racing date with HTTP 400 — turning healthy providers red on the
  nightly check. `sportsdata-mcp lint` now rejects any example date under 400 days old.
- **Four providers had no documentation at all** while their `doc_url` — rendered into
  every one of their tool descriptions — pointed at a GitHub 404. NBA and NRL had
  documentation that nothing linked to.
- **api-sports advertised ten sports and delivered eight**; handball and volleyball had
  hosts declared but no endpoints behind them.

### Excluded on purpose

- **SportDevs** — no DNS record on any host; the service no longer exists.
- **Live Golf API** — host resolves, every path returns "Application not found".
- **Fighting Tomatoes** — documented API paths return the site's 404 page.
- **TheSportsDB** — the free tier returns silently truncated data (an EPL table comes
  back with 5 rows of 20, with nothing marking it partial). A provider that quietly
  answers with a fifth of the table is worse than no provider.

## 0.23.1

- Spec fixes reach users only through a release: the OTA spec channel is not operational
  (no signing keys baked, no feed URL, no asset ever published).

## 0.23.0

- **ESPN Fantasy** — 27 tools across all five fantasy games, including the undocumented
  `allon` mega-view. Public leagues work with no credentials; private ones read an
  optional cookie.

## 0.22.x

- Entain APQ self-heals via a document-carrying retry when the persisted-query hash
  drifts.
- Token bucket debits before sleeping, so concurrent waiters cannot form a thundering
  herd at the upstream the limiter exists to protect.

## 0.21.x

- `tab_tournament` for tournament-nested competition events; `tab_racing_runner_form`;
  `betr_master_event` GroupTypeCode for full per-event market boards.

## 0.20.x

- `entain_racing_racecard` — the priced Ladbrokes racecard route.
- Keyless optional-OAuth degrades to anonymous instead of raising.

## 0.18.x

- DNS-over-HTTPS resolver lifecycle and connection-limit fixes (Polymarket).
