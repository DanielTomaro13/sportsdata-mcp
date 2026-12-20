"""TennisMyLife (TML-Database) — registration (offline) + live probes.

Keyless CSV provider for Open Era ATP match-by-match serve/return statistics
(1968 to present), ongoing ATP tournament results, and the full ATP player
biographical database hosted on GitHub.

Run the live tests with::

    pytest -m live tests/integration/test_tennismylife.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/tennismylife.yaml"
SEASON_YEAR = 2025  # completed ATP season — frozen shape


@pytest.fixture
async def tml_server():
    mcp, reg = build_server(Config(enabled_groups=["tennismylife.*"]))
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


async def test_tools_registered(tml_server):
    names = {t.name for t in await tml_server.list_tools()}
    assert {
        "tennismylife_ongoing",
        "tennismylife_season_matches",
        "tennismylife_players",
    } <= names


def test_provider_flags_and_csv_invariants():
    """Keyless, shape-verified, every endpoint decodes CSV, and ongoing comes first
    so doctor/coverage probes hit the compact text/plain file."""
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "tennismylife"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == (
        "https://raw.githubusercontent.com/Tennismylife/TML-Database/master"
    )
    assert spec.endpoints[0].name == "tennismylife_ongoing"
    for ep in spec.endpoints:
        assert ep.response_format == "csv", f"{ep.name} must declare response_format: csv"
        assert ep.name.startswith("tennismylife_")
        assert ep.examples, f"{ep.name} should ship an example"


def test_season_matches_requires_year_path_param():
    spec = load_spec(SPEC_PATH)
    season_ep = next(ep for ep in spec.endpoints if ep.name == "tennismylife_season_matches")
    year_param = next(p for p in season_ep.params if p.name == "year")
    assert year_param.in_ == "path"
    assert year_param.required is True
    assert season_ep.examples[0].params == {"year": SEASON_YEAR}


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_ongoing_tourneys_live(tml_server):
    try:
        rows = _payload(await tml_server.call_tool("tennismylife_ongoing", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"TennisMyLife GitHub raw unavailable: {e}")
    assert isinstance(rows, list)
    if not rows:
        pytest.skip("no ongoing ATP tournament rows currently published")
    row = rows[0]
    assert {
        "tourney_id",
        "tourney_name",
        "surface",
        "tourney_date",
        "winner_id",
        "winner_name",
        "loser_id",
        "loser_name",
        "score",
    } <= set(row)
    assert isinstance(row["winner_name"], str)


@pytest.mark.live
async def test_season_matches_2025_live(tml_server):
    try:
        rows = _payload(
            await tml_server.call_tool("tennismylife_season_matches", {"year": SEASON_YEAR})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"TennisMyLife GitHub raw unavailable: {e}")
    assert isinstance(rows, list)
    assert len(rows) > 2000, "a full ATP Tour season has ~2,900 matches"
    row = rows[0]
    assert {
        "tourney_id",
        "tourney_name",
        "surface",
        "indoor",
        "winner_name",
        "loser_name",
        "score",
        "w_ace",
        "l_ace",
        "w_svpt",
        "w_bpSaved",
        "w_bpFaced",
    } <= set(row)
    # Every CSV cell arrives as a string.
    assert isinstance(row["match_num"], str)


@pytest.mark.live
async def test_players_catalogue_live(tml_server):
    try:
        rows = _payload(await tml_server.call_tool("tennismylife_players", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"TennisMyLife GitHub raw unavailable: {e}")
    assert isinstance(rows, list)
    assert len(rows) > 5000, "ATP_Database.csv contains ~7,600+ players"
    row = rows[0]
    assert {
        "id",
        "player",
        "atpname",
        "birthdate",
        "height",
        "weight",
        "hand",
        "backhand",
        "ioc",
    } <= set(row)
