"""American Soccer Analysis (app.americansocceranalysis.com/api/v1) — offline + live probes.

Public keyless REST API covering MLS, NWSL, USL Championship, USL League One,
MLS Next Pro, and USL Super League Expected Goals (xG), Goals Added (g+), and
Expected Passing (xPass).

The offline tests pin the provider's core invariants — including the critical
constraint that `/{league}/players` must never expose `season_name` or `limit`
(which trigger HTTP 500 upstream) — and verify clean tool registration.

Run the live tests with::

    pytest -m live tests/integration/test_americansocceranalysis.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/americansocceranalysis.yaml"
_EXPECTED_LEAGUES = ["mls", "nwsl", "uslc", "usl1", "mlsnp", "usls"]
_EXPECTED_TOOLS = {
    "americansocceranalysis_teams",
    "americansocceranalysis_players",
    "americansocceranalysis_stadia",
    "americansocceranalysis_managers",
    "americansocceranalysis_referees",
    "americansocceranalysis_games",
    "americansocceranalysis_team_xgoals",
    "americansocceranalysis_player_xgoals",
    "americansocceranalysis_goalkeeper_xgoals",
    "americansocceranalysis_team_goals_added",
    "americansocceranalysis_player_goals_added",
    "americansocceranalysis_player_xpass",
}


@pytest.fixture
async def asa_server():
    mcp, reg = build_server(Config(enabled_groups=["americansocceranalysis.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        d = result.structured_content
        return d["result"] if set(d) == {"result"} else d
    return json.loads(result.content[0].text) if result.content else []


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(asa_server):
    names = {t.name for t in await asa_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_spec_metadata_and_keyless_contract():
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "americansocceranalysis"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://app.americansocceranalysis.com/api/v1"


def test_every_endpoint_declares_all_six_asa_leagues():
    spec = load_spec(_SPEC_PATH)
    for ep in spec.endpoints:
        league_params = [p for p in ep.params if p.name == "league"]
        assert len(league_params) == 1, f"{ep.name} missing required league path param"
        lp = league_params[0]
        assert lp.in_ == "path"
        assert lp.required is True
        assert lp.enum == _EXPECTED_LEAGUES


def test_players_endpoint_forbids_500_triggering_params():
    """Passing `season_name` or `limit` to `/{league}/players` returns HTTP 500."""
    spec = load_spec(_SPEC_PATH)
    players_ep = next(ep for ep in spec.endpoints if ep.name == "americansocceranalysis_players")
    param_names = {p.name for p in players_ep.params}
    assert "season_name" not in param_names
    assert "limit" not in param_names
    assert {"league", "player_id", "player_name"} == param_names


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_teams_live(asa_server):
    try:
        rows = _payload(await asa_server.call_tool("americansocceranalysis_teams", {"league": "mls"}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"American Soccer Analysis unavailable: {e}")
    assert isinstance(rows, list) and len(rows) >= 25
    assert {"team_id", "team_name", "team_short_name", "team_abbreviation"} <= set(rows[0])


@pytest.mark.live
async def test_team_xgoals_live(asa_server):
    try:
        rows = _payload(
            await asa_server.call_tool(
                "americansocceranalysis_team_xgoals",
                {"league": "mls", "season_name": "2025"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"American Soccer Analysis unavailable: {e}")
    assert isinstance(rows, list) and len(rows) >= 25
    assert {
        "team_id",
        "count_games",
        "goals_for",
        "goals_against",
        "xgoals_for",
        "xgoals_against",
        "xgoal_difference",
        "points",
        "xpoints",
    } <= set(rows[0])


@pytest.mark.live
async def test_team_goals_added_live(asa_server):
    try:
        rows = _payload(
            await asa_server.call_tool(
                "americansocceranalysis_team_goals_added",
                {"league": "mls", "season_name": "2025"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"American Soccer Analysis unavailable: {e}")
    assert isinstance(rows, list) and rows
    first = rows[0]
    assert {"team_id", "minutes", "data"} <= set(first)
    assert isinstance(first["data"], list) and first["data"]
    assert {"action_type", "goals_added_for", "goals_added_against"} <= set(first["data"][0])
