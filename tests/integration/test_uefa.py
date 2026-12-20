"""UEFA (uefa.com — match/standings/compstats APIs) — registration (offline) + live probes.

Official three-host REST API powering uefa.com across Champions League, Europa League,
Conference League, UEFA Euro, Nations League, and Women's Champions League. Keyless,
global, not geo-blocked.

Run the live tests with::

    pytest -m live tests/integration/test_uefa.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/uefa.yaml"
_EXPECTED_TOOLS = {
    "uefa_matches",
    "uefa_livescore",
    "uefa_standings",
    "uefa_player_rankings",
    "uefa_team_rankings",
}
# Completed 2024/25 UEFA Champions League — frozen seed that never drifts with the calendar.
UCL_COMPETITION_ID = 1
COMPLETED_SEASON_YEAR = 2025


@pytest.fixture
async def uefa_server():
    mcp, reg = build_server(Config(enabled_groups=["uefa.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(uefa_server):
    names = {t.name for t in await uefa_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_provider_flags_and_three_base_urls():
    """UEFA is keyless, live-verified, and uses all three dedicated subdomains."""
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "uefa"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True

    bases = spec.provider.base_urls
    assert bases == {
        "matches": "https://match.uefa.com/v5",
        "standings": "https://standings.uefa.com/v1",
        "stats": "https://compstats.uefa.com/v1",
    }
    used_bases = {ep.base for ep in spec.endpoints}
    assert used_bases == set(bases)


def test_season_year_documents_ending_year_convention():
    """UEFA seasonYear is the ENDING calendar year (2025 = 2024/25), opposite domestic APIs."""
    spec = load_spec(_SPEC_PATH)
    checked = 0
    for ep in spec.endpoints:
        for param in ep.params:
            if param.name == "seasonYear":
                assert "2024/25" in param.description, f"{ep.name}.seasonYear omits 2024/25 convention"
                assert param.required is True
                checked += 1
    assert checked == 4


async def test_required_params_in_schemas(uefa_server):
    tools = {t.name: t for t in await uefa_server.list_tools()}
    for name in ("uefa_matches", "uefa_standings", "uefa_player_rankings", "uefa_team_rankings"):
        required = set(tools[name].parameters.get("required") or [])
        assert {"competitionId", "seasonYear"} <= required


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_matches_and_livescore_live(uefa_server):
    """Completed UCL matches and global livescore both return top-level arrays."""
    try:
        matches = _payload(
            await uefa_server.call_tool(
                "uefa_matches",
                {
                    "competitionId": UCL_COMPETITION_ID,
                    "seasonYear": COMPLETED_SEASON_YEAR,
                    "offset": 0,
                    "limit": 5,
                    "order": "ASC",
                },
            )
        )
        live = _payload(await uefa_server.call_tool("uefa_livescore", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"UEFA match API unavailable: {e}")

    assert isinstance(matches, list) and len(matches) == 5
    first = matches[0]
    assert {"id", "homeTeam", "awayTeam", "score", "kickOffTime", "competition", "round"} <= set(first)
    # livescore is legitimately empty [] when no UEFA match is currently in play.
    assert isinstance(live, list)


@pytest.mark.live
async def test_standings_live(uefa_server):
    """Completed 2024/25 UCL standings return the league-phase table with qualification labels."""
    try:
        tables = _payload(
            await uefa_server.call_tool(
                "uefa_standings",
                {"competitionId": UCL_COMPETITION_ID, "seasonYear": COMPLETED_SEASON_YEAR},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"UEFA standings API unavailable: {e}")

    assert isinstance(tables, list) and tables
    table = tables[0]
    assert {"group", "items", "qualificationLabels", "round", "status"} <= set(table)
    assert table["items"]


@pytest.mark.live
async def test_player_and_team_rankings_live(uefa_server):
    """Compstats player and team leaderboards inline hydrated profiles and stringified stat values."""
    try:
        players = _payload(
            await uefa_server.call_tool(
                "uefa_player_rankings",
                {
                    "competitionId": UCL_COMPETITION_ID,
                    "seasonYear": COMPLETED_SEASON_YEAR,
                    "phase": "TOURNAMENT",
                    "stats": "goals",
                    "optionalFields": "PLAYER,TEAM",
                    "order": "DESC",
                    "limit": 5,
                    "offset": 0,
                },
            )
        )
        teams = _payload(
            await uefa_server.call_tool(
                "uefa_team_rankings",
                {
                    "competitionId": UCL_COMPETITION_ID,
                    "seasonYear": COMPLETED_SEASON_YEAR,
                    "phase": "TOURNAMENT",
                    "stats": "goals",
                    "optionalFields": "TEAM",
                    "order": "DESC",
                    "limit": 5,
                    "offset": 0,
                },
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"UEFA compstats API unavailable: {e}")

    assert isinstance(players, list) and len(players) == 5
    top_player = players[0]
    assert {"idProvider", "player", "playerId", "statistics", "team", "teamId"} <= set(top_player)
    assert top_player["statistics"] and isinstance(top_player["statistics"][0]["value"], str)

    assert isinstance(teams, list) and len(teams) == 5
    top_team = teams[0]
    assert {"idProvider", "statistics", "team", "teamId"} <= set(top_team)
    assert top_team["statistics"] and isinstance(top_team["statistics"][0]["value"], str)
