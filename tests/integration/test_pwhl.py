"""PWHL (thepwhl.com / HockeyTech) — registration (offline) + live probes.

Official LeagueStat / HockeyTech ModuleKit feed for the Professional Women's
Hockey League. Uses the public web-client query key embedded in thepwhl.com
(overridable via PWHL_API_KEY if rotated), so every tool works out of the box
with no user setup.

Run the live tests with::

    pytest -m live tests/integration/test_pwhl.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.http_client import HTTPClient
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec import AuthStaticQuery
from sportsdata_mcp.spec_loader import load_spec

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/pwhl.yaml"
SEASON_ID = 5  # completed 2024-25 Regular Season — frozen shape


@pytest.fixture
async def pwhl_server():
    mcp, reg = build_server(Config(enabled_groups=["pwhl.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(pwhl_server):
    names = {t.name for t in await pwhl_server.list_tools()}
    assert {
        "pwhl_seasons",
        "pwhl_teams",
        "pwhl_schedule",
        "pwhl_standings",
        "pwhl_top_scorers",
        "pwhl_top_goalies",
        "pwhl_scorebar",
    } <= names


def test_provider_flags_and_modulekit_defaults():
    """Keyless, shape-verified, static_query public key, and ModuleKit query defaults
    present on every endpoint sharing /feed/index.php."""
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "pwhl"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://lscluster.hockeytech.com"

    auth = spec.provider.auth["default"]
    assert isinstance(auth, AuthStaticQuery)
    assert auth.param == "key"
    assert auth.value == "446521baf8c38984"

    # Fast catalogue endpoint first for doctor/coverage probing.
    assert spec.endpoints[0].name == "pwhl_seasons"

    for ep in spec.endpoints:
        assert ep.name.startswith("pwhl_")
        assert ep.path == "/feed/index.php"
        assert ep.response_format == "json"
        assert not ep.classify
        defaults = {p.name: p.default for p in ep.params}
        assert defaults.get("feed") == "modulekit", f"{ep.name} missing feed=modulekit default"
        assert defaults.get("client_code") == "pwhl", f"{ep.name} missing client_code=pwhl default"
        assert defaults.get("fmt") == "json", f"{ep.name} missing fmt=json default"
        assert defaults.get("view"), f"{ep.name} missing view default"


async def test_public_key_ships_as_default():
    """Provider must construct and mint the public frontend key without PWHL_API_KEY set."""
    spec = load_spec(SPEC_PATH)
    saved = os.environ.pop("PWHL_API_KEY", None)
    try:
        http = HTTPClient(spec.provider, Config())
        param_name, value = await http.mint_auth("default")
        await http.aclose()
    finally:
        if saved is not None:
            os.environ["PWHL_API_KEY"] = saved
    assert param_name == "key"
    assert value == "446521baf8c38984"


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_seasons_and_teams_live(pwhl_server):
    try:
        seasons_body = _payload(await pwhl_server.call_tool("pwhl_seasons", {}))
        teams_body = _payload(await pwhl_server.call_tool("pwhl_teams", {"season_id": SEASON_ID}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"PWHL HockeyTech feed unavailable: {e}")
    seasons = seasons_body["SiteKit"]["Seasons"]
    assert seasons
    assert {"season_id", "season_name", "start_date", "end_date"} <= set(seasons[0])

    teams = teams_body["SiteKit"]["Teamsbyseason"]
    assert len(teams) >= 6
    assert {"id", "name", "city", "code", "nickname"} <= set(teams[0])


@pytest.mark.live
async def test_standings_and_leaders_live(pwhl_server):
    try:
        standings_body = _payload(
            await pwhl_server.call_tool("pwhl_standings", {"season_id": SEASON_ID})
        )
        scorers_body = _payload(
            await pwhl_server.call_tool("pwhl_top_scorers", {"season_id": SEASON_ID, "limit": 5})
        )
        goalies_body = _payload(
            await pwhl_server.call_tool("pwhl_top_goalies", {"season_id": SEASON_ID, "limit": 5})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"PWHL HockeyTech feed unavailable: {e}")

    # Statviewtype[0] is a repeatheader section row; real teams carry team_id.
    rows = standings_body["SiteKit"]["Statviewtype"]
    team_rows = [r for r in rows if "team_id" in r]
    assert len(team_rows) >= 6
    assert {"team_id", "team_code", "wins", "losses"} <= set(team_rows[0])

    scorers = scorers_body["SiteKit"]["Statviewtype"]
    assert scorers and {"player_id", "name", "first_name", "last_name"} <= set(scorers[0])

    goalies = goalies_body["SiteKit"]["Statviewtype"]
    assert goalies and {"player_id", "name", "position"} <= set(goalies[0])


@pytest.mark.live
async def test_schedule_and_scorebar_live(pwhl_server):
    try:
        sched_body = _payload(
            await pwhl_server.call_tool("pwhl_schedule", {"season_id": SEASON_ID})
        )
        bar_body = _payload(
            await pwhl_server.call_tool(
                "pwhl_scorebar", {"numberofdaysahead": 7, "numberofdaysback": 7}
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"PWHL HockeyTech feed unavailable: {e}")

    games = sched_body["SiteKit"]["Schedule"]
    assert len(games) >= 50
    assert {"id", "game_id", "season_id", "date_played", "home_team", "visiting_team"} <= set(
        games[0]
    )
    assert isinstance(bar_body["SiteKit"]["Scorebar"], list)
