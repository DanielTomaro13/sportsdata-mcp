"""MoneyPuck — offline spec invariants + live NHL analytics CSV probes.

Four public per-season NHL analytics CSV datasets decoded into JSON row arrays:
teams (~100 KB), goalies (~93 KB), skaters (LARGE ~3.4 MB), and lines (LARGE ~1.6 MB).

Run the live tests with::

    pytest -m live tests/integration/test_moneypuck.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/moneypuck.yaml"
SEASON = 2025  # Completed 2025-26 NHL season — frozen, schedule-independent seed

EXPECTED_TOOLS = {
    "moneypuck_teams",
    "moneypuck_goalies",
    "moneypuck_skaters",
    "moneypuck_lines",
}


@pytest.fixture
async def mp_server():
    mcp, reg = build_server(Config(enabled_groups=["moneypuck.*"]))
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


async def test_all_tools_registered(mp_server):
    names = {t.name for t in await mp_server.list_tools()}
    assert EXPECTED_TOOLS <= names


def test_provider_is_keyless_and_verified():
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "moneypuck"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True


def test_every_endpoint_is_csv_with_season_and_game_type():
    """All four endpoints serve CSV keyed by 4-digit start year + regular/playoffs."""
    spec = load_spec(SPEC_PATH)
    assert len(spec.endpoints) == len(EXPECTED_TOOLS)
    # Fast, small teams endpoint comes first so doctor/coverage probe it cleanly.
    assert spec.endpoints[0].name == "moneypuck_teams"
    for ep in spec.endpoints:
        assert ep.response_format == "csv", f"{ep.name} must declare response_format: csv"
        by_name = {p.name: p for p in ep.params}
        assert {"season", "game_type"} <= set(by_name)
        assert by_name["season"].in_ == "path" and by_name["season"].required is True
        assert by_name["game_type"].in_ == "path"
        assert by_name["game_type"].default == "regular"
        assert by_name["game_type"].enum == ["regular", "playoffs"]


def test_large_endpoints_are_documented_as_large():
    """skaters.csv (~3.4 MB) and lines.csv (~1.6 MB) must warn callers in their summaries."""
    spec = load_spec(SPEC_PATH)
    by_name = {ep.name: ep for ep in spec.endpoints}
    for name in ("moneypuck_skaters", "moneypuck_lines"):
        assert "LARGE" in by_name[name].summary
        assert "LARGE" in (by_name[name].response_hint or "")


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_teams_csv_live(mp_server):
    try:
        rows = _payload(
            await mp_server.call_tool(
                "moneypuck_teams",
                {"season": SEASON, "game_type": "regular"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"MoneyPuck unavailable: {e}")
    # 32 NHL teams × 5 situations = 160 rows.
    assert len(rows) == 160
    r = rows[0]
    assert {
        "team", "season", "name", "situation", "games_played",
        "xGoalsPercentage", "corsiPercentage", "fenwickPercentage",
        "iceTime", "xGoalsFor", "goalsFor",
    } <= set(r)
    situations = {row["situation"] for row in rows}
    assert {"all", "5on5", "5on4", "4on5", "other"} <= situations
    assert 0.0 <= float(r["xGoalsPercentage"]) <= 1.0


@pytest.mark.live
async def test_goalies_csv_live(mp_server):
    try:
        rows = _payload(
            await mp_server.call_tool(
                "moneypuck_goalies",
                {"season": SEASON, "game_type": "regular"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"MoneyPuck unavailable: {e}")
    assert len(rows) > 300
    r = rows[0]
    assert {
        "playerId", "season", "name", "team", "situation",
        "games_played", "icetime", "xGoals", "goals", "highDangerShots",
    } <= set(r)
    assert isinstance(r["playerId"], str)
    assert int(r["playerId"]) > 0
