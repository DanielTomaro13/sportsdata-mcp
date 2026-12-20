"""Live API response-contract tests.

Purpose
-------
Catch the two regressions that the offline suite cannot:

1. **We broke a spec** — a wrong path, base URL, or required param. The upstream
   answers with a 4xx, or with a 200 whose shape no longer matches what we
   documented in the spec's ``response_hint`` and in ``documentation/*.md``.
2. **The upstream changed shape** — it still answers 200 but the documented
   top-level keys are gone.

Each case calls a real tool against the real API and asserts the documented
top-level structure (and, for list payloads, the documented keys on the first
item). Expectations are written **explicitly** here (not derived from the spec) so
this file is an independent contract: if someone edits a ``response_hint`` to match
a drifted API, this test still fails until the change is acknowledged.

Resilience (so it never blocks a PR on something outside our control)
--------------------------------------------------------------------
* **FAIL** — the API responded but the structure is wrong, OR it returned a
  ``400 / 404 / 405 / 422`` (our path/params are wrong). This is a real contract break.
* **SKIP** — transient or environmental: a network error, timeout, ``5xx``, an
  auth/geo block (``401 / 403 / 429``), a non-JSON block page, a missing API key
  (e.g. ``DATAGOLF_KEY``), or a feed that legitimately returned an empty list.

Run locally with::

    pytest -m contract
    DATAGOLF_KEY=... pytest -m contract     # also exercises Data Golf
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_all_specs

# HTTP statuses that mean "our request was wrong" → a genuine contract break.
_BREAK_STATUSES = {400, 404, 405, 410, 422}


@dataclass(frozen=True)
class Contract:
    """One documented response shape to verify against the live API."""

    tool: str
    params: dict = field(default_factory=dict)
    # Required top-level keys when the payload is a JSON object.
    top_keys: tuple[str, ...] = ()
    # If set, the list to inspect: "" = the payload itself is a top-level array,
    # otherwise the name of the object key whose value is the list.
    list_at: str | None = None
    # Required keys on the first element of that list.
    item_keys: tuple[str, ...] = ()


# ─── The contract table ──────────────────────────────────────────────────
# Verified live 2026-06-06. Stable historical ids are used where a fixed target
# is needed (e.g. a 2025 MLB gamePk) so the shape doesn't drift with the calendar.
CONTRACTS: list[Contract] = [
    # ParlayAPI public preview can legitimately contain zero events. A filtered
    # archive result describes stored rows, including result-only records.
    Contract("parlayapi_nba_preview", {}, ("demo", "sport_key", "events_returned", "events"),
             "events", ("id", "home_team", "away_team", "bookmakers")),
    Contract("parlayapi_archive_coverage", {"sport_key": "basketball_nba", "source": "draftkings_an"},
             ("filters_applied", "summary", "by_sport", "by_source", "unavailable_metrics")),
    # ── MLB (statsapi.mlb.com — public) ──
    Contract("mlb_teams", {"sportId": 1}, ("teams",), "teams", ("id", "name", "abbreviation")),
    Contract("mlb_schedule", {"sportId": 1, "date": "2025-09-01"}, ("dates", "totalGames")),
    Contract("mlb_standings", {"leagueId": "103,104", "season": 2025}, ("records",), "records", ("teamRecords",)),
    Contract("mlb_boxscore", {"gamePk": 776498}, ("teams",)),
    Contract("mlb_live_feed", {"gamePk": 776498}, ("gamePk", "gameData", "liveData")),
    Contract("mlb_player", {"personId": 592450}, ("people",), "people", ("id", "fullName")),
    Contract("mlb_leaders", {"leaderCategories": ["homeRuns"], "season": 2025, "limit": 5}, ("leagueLeaders",)),
    Contract("mlb_meta", {"type": "positions"}, list_at="", item_keys=("code", "abbrev", "type")),
    Contract("mlb_awards_list", {}, ("awards",), "awards", ("id", "name")),
    Contract("mlb_seasons_all", {"sportId": 1}, ("seasons",), "seasons", ("seasonId", "seasonStartDate", "seasonEndDate")),
    Contract("mlb_people_changes", {"updatedSince": "2026-06-01T00:00:00Z"}, ("people",), "people", ("id", "fullName")),
    # ── OpenF1 (api.openf1.org — public) ──
    Contract("openf1_sessions", {"session_key": "latest"}, list_at="", item_keys=("session_key", "session_name")),
    Contract("openf1_meetings", {"meeting_key": "latest"}, list_at="", item_keys=("meeting_key", "meeting_name")),
    Contract("openf1_drivers", {"session_key": "latest"}, list_at="", item_keys=("driver_number", "full_name")),
    # ── Cricket Australia (apiv2.cricket.com.au — public) ──
    Contract("cricketaustralia_fixtures", {"isCompleted": True, "limit": 5}, ("fixtures",), "fixtures", ("id", "competitionId")),
    Contract("cricketaustralia_teams", {}, ("teams",), "teams", ("id", "name")),
    Contract("cricketaustralia_competitions", {}, ("competitions",)),
    # ── ESPN (site.api.espn.com — public) ──
    Contract("espn_scoreboard", {"sport": "baseball", "league": "mlb"}, ("leagues", "events")),
    Contract("espn_teams", {"sport": "baseball", "league": "mlb"}, ("sports",)),
    # ── ESPN Fantasy (lm-api-reads.fantasy.espn.com — public) ──
    # Seed: the games catalogue (no ids at all) + public league 1234, whose 2018 season
    # is complete and frozen, so neither shape drifts with the calendar.
    Contract("espnfantasy_games", {}, list_at="", item_keys=("abbrev", "id", "currentSeasonId")),
    Contract(
        "espnfantasy_league_settings",
        {"game": "ffl", "seasonId": 2018, "leagueId": 1234},
        ("settings", "status"),
    ),
    Contract(
        "espnfantasy_draft",
        {"game": "ffl", "seasonId": 2018, "leagueId": 1234},
        ("draftDetail",),
    ),
    # ── Squiggle (api.squiggle.com.au — public, AFL models) ──
    # Seeds with no date in them: the club list and the model list are both stable.
    Contract("squiggle_teams", {"q": "teams"}, ("teams",), "teams", ("id", "name", "abbrev")),
    Contract("squiggle_sources", {"q": "sources"}, ("sources",), "sources", ("id", "name")),
    # ── NHL (api-web.nhle.com — public) ──
    # A completed 2024-25 game and a frozen season id, so neither shape drifts.
    Contract("nhl_seasons", {}, ("seasons",), "seasons", ("id", "standingsStart")),
    Contract(
        "nhl_boxscore",
        {"gameId": 2024020500},
        ("id", "homeTeam", "awayTeam", "playerByGameStats"),
    ),
    Contract(
        "nhl_club_schedule",
        {"team": "TOR", "season": "20242025"},
        ("games",),
        "games",
        ("id", "gameDate", "homeTeam", "awayTeam"),
    ),
    # ── Sleeper (api.sleeper.app — public read API) ──
    # Sleeper's own docs example league: a completed 2018 season, so it can't drift.
    Contract("sleeper_league", {"league_id": "289646328504385536"},
             ("league_id", "name", "season", "scoring_settings", "roster_positions")),
    Contract("sleeper_league_rosters", {"league_id": "289646328504385536"},
             list_at="", item_keys=("roster_id", "owner_id", "players")),
    Contract("sleeper_league_users", {"league_id": "289646328504385536"},
             list_at="", item_keys=("user_id", "display_name")),
    # ── Jolpica F1 (api.jolpi.ca — public, Ergast successor) ──
    # 2024 is complete, so these shapes are frozen. The envelope IS the contract here.
    Contract("jolpicaf1_races", {"season": "2024", "format": "json"}, ("MRData",)),
    Contract("jolpicaf1_driver_standings", {"season": "2024", "format": "json"}, ("MRData",)),
    # ── Chess (lichess.org + api.chess.com — public) ──
    Contract("lichess_leaderboard", {"count": 5, "perf": "blitz"}, ("users",),
             "users", ("id", "username")),
    Contract("chesscom_player", {"username": "hikaru"},
             ("username", "player_id", "joined", "status")),
    Contract("chesscom_titled_players", {"title": "GM"}, ("players",)),
    # ── OpenDota / OpenLigaDB / EuroLeague / NCAA (public, keyless) ──
    # 2024 seasons are complete, so these shapes are frozen.
    Contract("opendota_heroes", {}, list_at="", item_keys=("id", "localized_name", "primary_attr")),
    Contract("openligadb_table", {"league": "bl1", "season": "2024"},
             list_at="", item_keys=("teamName", "points", "goals", "opponentGoals")),
    Contract("openligadb_leagues", {}, list_at="",
             item_keys=("leagueId", "leagueName", "leagueShortcut", "leagueSeason")),
    Contract("euroleague_seasons", {"competition": "E"}, ("total", "data"),
             "data", ("code", "name", "year")),
    Contract("euroleague_game_stats", {"competition": "E", "season": "E2024", "gameCode": 1},
             ("local", "road")),
    Contract("ncaa_rankings",
             {"sport": "football", "division": "fbs", "poll": "associated-press"},
             ("sport", "title", "data")),
    # ── Motorsport: MotoGP / Formula E / NASCAR (public, keyless) ──
    # Seasons lists and a completed 2024 NASCAR season: no calendar drift.
    Contract("motogp_seasons", {}, list_at="", item_keys=("id", "year")),
    Contract("formulae_championships", {}, ("championships",),
             "championships", ("id", "name", "status")),
    Contract("nascar_race_list", {"season": 2024}, ("series_1", "series_2", "series_3")),
    # ── Football-Data.co.uk (CSV, public) ──
    # 2024/25 is complete. This row also proves the CSV decoder is still wired up.
    Contract("footballdatauk_season", {"season": "2425", "division": "E0"},
             list_at="", item_keys=("Div", "Date", "HomeTeam", "AwayTeam", "FTR")),
    # ── NBA (cdn.nba.com — public) ──
    Contract("nba_scoreboard_today", {}, ("scoreboard",)),
    Contract("nba_schedule", {}, ("leagueSchedule",)),
    # ── NRL (mc.championdata.com — public) ──
    Contract("nrl_competitions", {}, ("competitionDetails",)),
    # ── AFL (api.afl.com.au — public core) ──
    Contract("afl_competitions_list", {}, ("meta", "competitions"), "competitions", ("id",)),
    # ── Data Golf (needs DATAGOLF_KEY → skips in CI) ──
    Contract("datagolf_player_list", {}, list_at="", item_keys=("dg_id", "player_name")),
    Contract("datagolf_approach_skill", {}, ("last_updated", "time_period", "data"), "data", ("dg_id", "player_name")),
    Contract("datagolf_hist_results_event_list", {}, list_at="", item_keys=("event_id", "event_name", "calendar_year", "tour")),
    # ── Firecrawl Alexandria (needs FIRECRAWL_API_KEY → skips in CI; discovery is free) ──
    Contract("firecrawl_alexandria_search", {"query": "NFL injury report", "limit": 3}, ("success", "data")),
    # ── Kalshi (api.elections.kalshi.com — public market data) ──
    Contract("kalshi_markets", {"limit": 2}, ("cursor", "markets"), "markets", ("ticker", "event_ticker", "title", "status")),
    Contract("kalshi_series_list", {"category": "Sports"}, ("series",), "series", ("ticker", "title", "category")),
    Contract("kalshi_exchange_status", {}, ("exchange_active", "trading_active")),
    Contract("kalshi_structured_targets", {"page_size": 2}, ("cursor", "structured_targets"), "structured_targets", ("id", "name", "type")),
    # ── Polymarket (geo-gated: skips where edge-blocked, verifies from US runners) ──
    Contract("polymarket_markets", {"limit": 2, "active": True, "closed": False}, list_at="", item_keys=("id", "question", "slug")),
    Contract("polymarket_events", {"limit": 2, "active": True, "closed": False}, list_at="", item_keys=("id", "title", "slug")),
    # ── X/Twitter (needs X_BEARER_TOKEN → skips without one) ──
    Contract("twitter_user_by_username", {"username": "NBA"}, ("data",)),
    Contract("twitter_trends", {"woeid": 1}, ("data",)),
    # ── Premier League (premierleague.com private APIs — public, global, runs in CI) ──
    Contract("pl_competitions", {"limit": 5}, ("pagination", "data"), "data", ("id", "name")),
    Contract("pl_teams", {"cid": 8, "limit": 60}, ("pagination", "data"), "data", ("id", "name", "shortName")),
    Contract("pl_standings", {"cid": 8, "sid": 2025, "live": False}, ("matchweek", "tables")),
    Contract("pl_player_leaderboard", {"cid": 8, "sid": 2025, "sort": "goals:desc", "limit": 5}, ("pagination", "data")),
    # ── LaLiga (apim.laliga.com — ships a public key; global, runs in CI unless the key rotated) ──
    Contract("laliga_competitions", {}, ("competitions",), "competitions", ("id", "slug", "opta_id")),
    Contract("laliga_standing", {"slug": "laliga-easports-2025"}, ("total", "standings"), "standings", ("position", "points", "team")),
    Contract("laliga_players_stats", {"slug": "laliga-easports-2025", "limit": 5}, ("total", "player_stats"), "player_stats", ("slug", "opta_id", "stats")),
    Contract("laliga_matches", {"subscription": "laliga-easports-2025", "competition": "primera-division", "gameweek": 1, "limit": 10}, ("total", "matches"), "matches", ("slug", "home_team", "away_team", "competition")),
    # ── Serie A (api-sdp.legaseriea.it — public no-auth; global, runs in CI) ──
    Contract("seriea_competitions", {}, ("competitions",), "competitions", ("competitionId", "name")),
    Contract("seriea_seasons", {}, ("seasons",), "seasons", ("seasonId", "seasonName")),
    Contract("seriea_standings", {"seasonId": "serie-a::Football_Season::5f0e080fc3a44073984b75b3a8e06a8a"}, ("standings",), "standings", ("type", "teams")),
    Contract("seriea_team_stats", {"seasonId": "serie-a::Football_Season::5f0e080fc3a44073984b75b3a8e06a8a"}, ("teams",), "teams", ("teamId", "stats")),
    Contract("seriea_matches", {"seasonId": "serie-a::Football_Season::5f0e080fc3a44073984b75b3a8e06a8a"}, ("matches",), "matches", ("matchId", "home", "away", "status")),
    # ── Bookmakers (often geo/bot-blocked from CI → skip; verified locally) ──
    # These pin each book's response shape for local regression value; in CI they
    # mostly skip because GitHub's runners are geo/bot-blocked by the AU books.
    Contract("tab_sports", {}, ("sports",)),
    Contract("pinnacle_sports", {}, list_at="", item_keys=("id", "matchupCount")),
    Contract("racingandsports_todays_racing", {}, list_at="", item_keys=("Discipline", "Countries")),
    Contract("sportsbet_upcoming_events", {}, list_at="", item_keys=("id", "name", "className")),
    Contract("pointsbet_events_nextup", {}, ("events",)),
    Contract("betr_event_types", {}, ("Items",)),
    Contract("unibet_kambi_odds_ladder", {}, list_at="", item_keys=("name", "steps")),
    Contract("entain_racing_search", {}, ("facets", "meta")),
    Contract("fanduel_racing_quicklinks", {}, list_at="", item_keys=("id", "name", "quicklinks")),
    Contract("betfair_navigation", {"nodeIds": ["EVENT_TYPE:7"]}, ("nodes", "edges")),
    Contract("dabble_active_competitions", {}, ("data",)),
    Contract("dabble_competition_fixtures", {"competitionId": "ad4c78ec-e39d-45ee-8cec-ff5d485a3205"}, ("data",)),
    # ── PuntersEdge demo (api.puntersedge.online — keyless, NOT geo-blocked → runs in CI) ──
    # The keyless sandbox is the only seed available: the keyed tools 401 without a key
    # and would skip on every run, which is a contract row that never fires. These three
    # need no params, so they are schedule-independent; they skip on their own when the
    # list is empty, which overnight in Australia it legitimately is.
    Contract("puntersedge_demo_racing_next_to_go", {}, ("demo", "races"), "races",
             ("race_id", "venue", "race_number", "category", "start_time", "runners")),
    Contract("puntersedge_demo_best_odds", {}, ("demo", "events"), "events",
             ("home_team", "away_team", "commence_time", "selections", "arb_exists")),
    Contract("puntersedge_demo_book_sport", {"book": "sportsbet", "sport": "afl"},
             ("demo", "book", "sport", "type", "items")),
    # ── SuperCoach (supercoach.com.au — public, no auth, not geo-blocked → runs in CI) ──
    # Uniform surface across all 7 games; AFL (calendar-year, in-season) is the probe.
    Contract("supercoach_settings", {"sport": "afl", "year": 2026}, ("competition", "system", "game")),
    Contract("supercoach_teams", {"sport": "afl", "year": 2026}, list_at="", item_keys=("id", "name", "abbrev")),
    Contract(
        "supercoach_players",
        {"sport": "afl", "year": 2026, "round": 1, "embed": "player_stats"},
        list_at="",
        item_keys=("id", "first_name", "last_name", "player_stats"),
    ),
    Contract(
        "supercoach_real_fixture",
        {"sport": "afl", "year": 2026, "round": 1, "page_size": 5},
        list_at="",
        item_keys=("id", "team1", "team2", "round"),
    ),
    Contract("supercoach_player", {"sport": "afl", "year": 2026, "id": 1}, ("id", "first_name", "team_id")),
    Contract("supercoach_leagues", {"sport": "afl", "year": 2026}, list_at="", item_keys=("id", "name", "code", "type")),
    # draft mode (mode=draft) — players carry the extra top-level predraft_rank
    Contract(
        "supercoach_players",
        {"sport": "afl", "year": 2026, "mode": "draft", "round": 1, "embed": "player_stats"},
        list_at="",
        item_keys=("id", "first_name", "predraft_rank"),
    ),
    # ── NBL (prod.rosetta.nbl.com.au — public, referer-gated; runs in CI) ──
    # Enveloped {type, count, data:[…]}; NBL26 (year 2025) is the current season.
    Contract("nbl_seasons", {}, ("type", "count", "data"), "data", ("id", "name", "year", "season_type")),
    Contract("nbl_teams", {}, ("type", "count", "data"), "data", ("id", "name", "team_code")),
    Contract("nbl_ladder", {"year": 2025, "seasonType": "regular"}, ("type", "count", "data"), "data", ("position", "won", "lost")),
    Contract("nbl_schedule", {"year": 2025, "seasonType": "all"}, ("type", "count", "data"), "data", ("id", "round", "home_team", "away_team")),
    Contract("nbl_players", {"year": 2025}, ("type", "count", "data"), "data", ("jersey_number", "player", "team")),
    Contract("nbl_match_boxscore", {"matchId": "3d09795f-58a7-11f1-aed3-b7a799a5060e"}, ("type", "count", "data"), "data",
             ("home_score", "away_score", "player_match_statistics", "team_match_statistics")),
    Contract("nbl_news", {"limit": 5}, list_at="", item_keys=("id", "title", "slug", "published_date")),
    # ── WTA (api.wtatennis.com — official, public, no auth; runs in CI) ──
    Contract(
        "wta_rankings",
        {"type": "rankSingles", "metric": "singles", "pageSize": 5},
        list_at="",
        item_keys=("player", "ranking", "points", "movement"),
    ),
    Contract("wta_players", {"name": "Swiatek"}, ("pageInfo", "content"), "content", ("id", "fullName", "countryCode")),
    Contract("wta_player", {"playerId": 320760}, ("id", "fullName", "countryCode")),
    Contract("wta_tournaments", {"pageSize": 5}, ("pageInfo", "content"), "content", ("tournamentGroup", "year", "title")),
    Contract("wta_tournament_matches", {"groupId": 901, "year": 2025}, ("tournament", "matches")),
    Contract("wta_tournament_players", {"groupId": 901, "year": 2025}, ("events",), "events", ("eventTypeCode", "eventPlayers")),
    # ── UFC CloudFront Live v3 (d29dxerjsp82wz.cloudfront.net — public, no auth) ──
    Contract("ufc_live_event", {"eventId": 1256}, ("LiveEventDetail",)),
    Contract("ufc_live_fight", {"fightId": 9371}, ("LiveFightDetail",)),
    # ── Matchbook Betting Exchange (api.matchbook.com — public, no auth) ──
    Contract("matchbook_sports", {"offset": 0, "per_page": 20, "order": "name asc", "status": "active"},
             ("total", "per-page", "offset", "sports"), "sports", ("id", "name", "type")),
    Contract("matchbook_navigation", {"offset": 0, "per_page": 20},
             list_at="", item_keys=("tree-id", "id", "url-name", "meta-tags", "name")),
    Contract("matchbook_events", {"offset": 0, "per_page": 3, "states": "open", "exchange_type": "back-lay",
                                  "odds_type": "DECIMAL", "include_prices": True, "price_depth": 3},
             ("offset", "per-page", "total", "events"), "events", ("id", "name", "sport-id", "start", "status")),
    # ── Smarkets Betting Exchange (api.smarkets.com — public, no auth) ──
    Contract("smarkets_events", {"state": "upcoming", "limit": 5},
             ("events", "pagination"), "events", ("id", "name", "slug", "full_slug", "bettable")),
    Contract("smarkets_popular_events", {"sport": "football"}, ("popular_event_ids",)),
    # ── Action Network (api.actionnetwork.com — public multi-book US odds & splits) ──
    Contract("actionnetwork_books", {}, ("books",), "books", ("id", "display_name", "source_name")),
    Contract("actionnetwork_scoreboard", {"league": "nba", "bookIds": "15,30,68,69,75,123,79", "periods": "event"},
             ("league", "games", "market_rules", "content_live_count")),
    Contract("actionnetwork_public_betting", {"league": "nba", "bookIds": "15", "periods": "event"},
             ("league", "games", "market_rules", "content_live_count")),
    # ── SX Bet Exchange (api.sx.bet — public, no auth) ──
    Contract("sxbet_sports", {}, ("status", "data"), "data", ("sportId", "label")),
    Contract("sxbet_leagues", {"sportId": 1}, ("status", "data"), "data", ("leagueId", "label", "sportId", "active")),
    Contract("sxbet_markets_active", {"sportIds": "1", "pageSize": 5}, ("status", "data")),
    # ── Manifold Markets (api.manifold.markets — public prediction markets) ──
    Contract("manifold_markets", {"limit": 5}, list_at="", item_keys=("id", "question", "slug", "outcomeType", "volume")),
    Contract("manifold_bets", {"limit": 5}, list_at="", item_keys=("id", "contractId", "amount", "outcome", "probBefore", "probAfter")),
    Contract("manifold_groups", {}, list_at="", item_keys=("id", "slug", "name", "totalMembers")),
    # ── Official World Golf Ranking (apiweb.owgr.com — public, no auth) ──
    Contract("owgr_rankings", {"pageSize": 25, "pageNumber": 1, "regionId": 0, "countryId": 0},
             ("rankingsList", "totalNumberOfPages", "totalNumberOfRankings"),
             "rankingsList", ("id", "rank", "player", "pointsAverage", "pointsTotal")),
    # ── World Rugby (api.wr-rims-prod.pulselive.com — official, public, no auth) ──
    Contract("worldrugby_rankings", {"type": "mru"}, ("label", "entries", "effective"),
             "entries", ("team", "pts", "pos", "previousPts", "previousPos")),
    Contract("worldrugby_events", {"pageSize": 5, "page": 0}, ("pageInfo", "content"),
             "content", ("id", "label", "sport", "start", "end")),
    Contract("worldrugby_teams", {"pageSize": 5, "page": 0}, ("pageInfo", "content"),
             "content", ("id", "sport", "type", "countryCode", "naming")),
    # ── UEFA Official Competitions (match/standings/compstats.uefa.com — public) ──
    Contract("uefa_matches", {"competitionId": 1, "seasonYear": 2025, "offset": 0, "limit": 5, "order": "ASC"},
             list_at="", item_keys=("id", "homeTeam", "awayTeam", "score", "kickOffTime", "competition")),
    Contract("uefa_standings", {"competitionId": 1, "seasonYear": 2025},
             list_at="", item_keys=("group", "items", "qualificationLabels", "round", "status")),
    Contract("uefa_player_rankings", {"competitionId": 1, "seasonYear": 2025, "phase": "TOURNAMENT",
                                      "stats": "goals", "optionalFields": "PLAYER,TEAM", "order": "DESC",
                                      "limit": 5, "offset": 0},
             list_at="", item_keys=("idProvider", "player", "playerId", "statistics", "team", "teamId")),
    # ── American Soccer Analysis (app.americansocceranalysis.com — public xG/g+) ──
    Contract("americansocceranalysis_teams", {"league": "mls"},
             list_at="", item_keys=("team_id", "team_name", "team_short_name", "team_abbreviation")),
    Contract("americansocceranalysis_team_xgoals", {"league": "mls", "season_name": "2025"},
             list_at="", item_keys=("team_id", "count_games", "goals_for", "xgoals_for", "xgoals_against", "points", "xpoints")),
    Contract("americansocceranalysis_team_goals_added", {"league": "mls", "season_name": "2025"},
             list_at="", item_keys=("team_id", "minutes", "data")),
    # ── StatsBomb / Hudl Open Data (raw.githubusercontent.com/hudl/open-data) ──
    Contract("statsbomb_competitions", {},
             list_at="", item_keys=("competition_id", "season_id", "competition_name", "season_name")),
    Contract("statsbomb_matches", {"competition_id": 43, "season_id": 106},
             list_at="", item_keys=("match_id", "match_date", "home_team", "away_team", "home_score", "away_score")),
    Contract("statsbomb_lineups", {"match_id": 3869685},
             list_at="", item_keys=("team_id", "team_name", "lineup")),
    # ── Baseball Savant / MLB Statcast (baseballsavant.mlb.com — CSV, public) ──
    Contract("baseballsavant_expected_stats", {"type": "batter", "year": 2025, "min": "q", "csv": "true"},
             list_at="", item_keys=("player_id", "year", "pa", "ba", "est_ba", "est_woba")),
    Contract("baseballsavant_exit_velo_barrels", {"type": "batter", "year": 2025, "min": "q", "csv": "true"},
             list_at="", item_keys=("player_id", "attempts", "avg_hit_speed", "barrels", "brl_percent")),
    Contract("baseballsavant_sprint_speed", {"year": 2025, "min": "10", "csv": "true"},
             list_at="", item_keys=("player_id", "team", "sprint_speed", "hp_to_1b")),
    # ── MoneyPuck NHL Analytics (moneypuck.com — CSV, public) ──
    Contract("moneypuck_teams", {"season": 2025, "game_type": "regular"},
             list_at="", item_keys=("season", "name", "situation", "games_played", "xGoalsPercentage", "corsiPercentage")),
    Contract("moneypuck_goalies", {"season": 2025, "game_type": "regular"},
             list_at="", item_keys=("playerId", "season", "name", "team", "situation", "xGoals", "goals")),
    # ── nflverse NFL Data (GitHub CSV, public) ──
    Contract("nflverse_teams", {}, list_at="", item_keys=("season", "team", "nfl", "espn", "pfr", "full")),
    Contract("nflverse_trades", {}, list_at="", item_keys=("trade_id", "season", "trade_date", "gave", "received")),
    Contract("nflverse_games", {}, list_at="", item_keys=("game_id", "season", "week", "away_team", "home_team", "spread_line", "total_line")),
    # ── nfelo NFL Elo Ratings & Spread Projections (GitHub CSV, public) ──
    Contract("nfelo_elo_snapshot", {}, list_at="", item_keys=("season", "week", "team", "nfelo_base", "qb_adj", "nfelo", "pts_vs_avg")),
    Contract("nfelo_predictions", {}, list_at="", item_keys=("home_team", "away_team", "nfelo_projected_home_spread")),
    Contract("nfelo_games", {}, list_at="", item_keys=("game_id", "starting_nfelo_home", "starting_nfelo_away", "hfa_mod")),
    # ── BartTorvik College Basketball Analytics (barttorvik.com — CSV, public) ──
    Contract("barttorvik_team_results", {"year": 2025},
             list_at="", item_keys=("rank", "team", "conf", "record", "adjoe", "adjde", "barthag")),
    Contract("barttorvik_four_factors", {"year": 2025},
             list_at="", item_keys=("TeamName", "eFG%", "eFG% Def", "FTR", "OR%", "DR%", "TO%")),
    # ── FantasyCalc Trade Values (api.fantasycalc.com — public, no auth) ──
    Contract("fantasycalc_values", {"isDynasty": True, "numQbs": 1, "numTeams": 12, "ppr": 1},
             list_at="", item_keys=("player", "value", "overallRank", "positionRank", "trend30Day")),
    # ── TennisMyLife ATP Match History (GitHub CSV, public) ──
    Contract("tennismylife_season_matches", {"year": 2025},
             list_at="", item_keys=("tourney_id", "tourney_name", "surface", "winner_name", "loser_name", "score")),
    Contract("tennismylife_players", {}, list_at="", item_keys=("id", "player", "atpname", "birthdate")),
    # ── PWHL Official HockeyTech Feed (lscluster.hockeytech.com — public web key) ──
    Contract("pwhl_seasons", {}, ("SiteKit",)),
    Contract("pwhl_teams", {"season_id": 5}, ("SiteKit",)),
    Contract("pwhl_standings", {"season_id": 5}, ("SiteKit",)),
    # ── Riot LoL Esports Official API (esports-api.lolesports.com — public web key) ──
    Contract("lolesports_leagues", {"hl": "en-US"}, ("data",)),
    Contract("lolesports_tournaments", {"leagueId": "98767991302996019", "hl": "en-US"}, ("data",)),
    Contract("lolesports_schedule", {"leagueId": "98767991302996019", "hl": "en-US"}, ("data",)),
    # ── OpenWEC Endurance Racing (api.openwec.com — public, no auth) ──
    Contract("openwec_series", {}, list_at="", item_keys=("id", "key", "name")),
    Contract("openwec_seasons", {"series_key": "WEC"}, list_at="", item_keys=("id", "raw_id", "year", "label")),
    Contract("openwec_events", {"series_key": "WEC", "year": 2025}, list_at="", item_keys=("id", "raw_id", "name", "round")),
]


@pytest.fixture
async def contract_server():
    """A server with every group enabled (so any tool in the table is callable)."""
    specs = load_all_specs()
    groups = sorted({t.group for s in specs for t in list(s.endpoints) + list(s.dispatchers)})
    mcp, reg = build_server(Config(enabled_groups=groups))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text) if result.content else None


def _is_contract_break(err: Exception) -> bool:
    """True only when the error means *our request* was wrong (a real break)."""
    m = re.search(r"HTTP (\d{3})", str(err))
    return bool(m) and int(m.group(1)) in _BREAK_STATUSES


# ─── offline guard ───────────────────────────────────────────────────────
# Runs in the deterministic suite (no `live` marker). A typo'd or renamed tool in
# the table would otherwise raise "Unknown tool" at call time — which the live test
# classifies as a SKIP — so the contract would silently stop running. This fails
# loudly instead, with no network needed.


async def test_contract_table_is_well_formed(contract_server):
    registered = {t.name for t in await contract_server.list_tools()}
    unknown = sorted({c.tool for c in CONTRACTS} - registered)
    assert not unknown, f"contract table references tools that don't exist: {unknown}"
    # every row must assert *something* (a no-op contract is a silent gap)
    empty = [c.tool for c in CONTRACTS if not c.top_keys and c.list_at is None]
    assert not empty, f"contract rows with no expectations: {empty}"


# ─── live contract checks ─────────────────────────────────────────────────


@pytest.mark.live
@pytest.mark.contract
@pytest.mark.parametrize("c", CONTRACTS, ids=lambda c: c.tool)
async def test_response_contract(contract_server, c: Contract):
    try:
        result = await contract_server.call_tool(c.tool, c.params)
    except (MCPToolError, RuntimeError, ValueError) as e:
        if _is_contract_break(e):
            pytest.fail(f"{c.tool} {c.params}: contract break — {e}")
        pytest.skip(f"{c.tool}: unreachable / blocked / keyless — {e}")

    payload = _payload(result)
    assert payload is not None, f"{c.tool}: empty response body"

    # Top-level object keys (documented structure).
    if c.top_keys:
        assert isinstance(payload, dict), f"{c.tool}: expected an object, got {type(payload).__name__}"
        missing = [k for k in c.top_keys if k not in payload]
        assert not missing, f"{c.tool}: missing documented top-level keys {missing}; got {sorted(payload)[:12]}"

    # List shape + the documented keys on its first element.
    if c.list_at is not None:
        seq = payload if c.list_at == "" else payload.get(c.list_at)
        assert isinstance(seq, list), f"{c.tool}: expected a list at {c.list_at or '<root>'!r}, got {type(seq).__name__}"
        if not seq:
            pytest.skip(f"{c.tool}: list at {c.list_at or '<root>'!r} is empty (data availability)")
        first = seq[0]
        assert isinstance(first, dict), f"{c.tool}: list items should be objects"
        missing = [k for k in c.item_keys if k not in first]
        assert not missing, f"{c.tool}: list item missing documented keys {missing}; got {sorted(first)[:12]}"
