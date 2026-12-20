"""nflverse — registration & structural invariants (offline) + live CSV probes.

Open-source NFL historical & reference datasets (nfldata + nflverse-data GitHub
releases), all served as keyless CSV downloads decoded into JSON row objects.

Run the live tests with::

    pytest -m live tests/integration/test_nflverse.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/nflverse.yaml"
_EXPECTED_TOOLS = {
    "nflverse_teams",
    "nflverse_combine",
    "nflverse_draft_picks",
    "nflverse_trades",
    "nflverse_injuries",
    "nflverse_rosters",
    "nflverse_depth_charts",
    "nflverse_games",
}


@pytest.fixture
async def nflverse_server():
    mcp, reg = build_server(Config(enabled_groups=["nflverse.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        d = result.structured_content
        return d["result"] if set(d) == {"result"} else d
    return json.loads(result.content[0].text) if result.content else []


def _raw_spec() -> dict:
    return yaml.safe_load(_SPEC_PATH.read_text())


# ─── offline ────────────────────────────────────────────────────────────


async def test_all_tools_registered(nflverse_server):
    names = {t.name for t in await nflverse_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_provider_flags_and_csv_invariants():
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "nflverse"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert set(spec.provider.base_urls) == {"nfldata", "releases"}
    assert {ep.name for ep in spec.endpoints} == _EXPECTED_TOOLS
    assert all(ep.response_format == "csv" for ep in spec.endpoints)
    # Every declared base_url must be actively referenced by at least one endpoint.
    used_bases = {ep.base for ep in spec.endpoints}
    assert used_bases == set(spec.provider.base_urls)
    # 404 endpoint must stay excluded.
    assert not any("ngs" in ep.name or "nextgen" in ep.path for ep in spec.endpoints)


def test_fast_probe_endpoints_come_first_in_each_group():
    """Doctor probes the first GET with an example in each group. Keep fast, small,
    zero-param CSVs first in reference (~91 KB) and rosters (~287 KB)."""
    spec = load_spec(_SPEC_PATH)
    first_by_group: dict[str, str] = {}
    for ep in spec.endpoints:
        first_by_group.setdefault(ep.group, ep.name)
    assert first_by_group["nflverse.reference"] == "nflverse_teams"
    assert first_by_group["nflverse.rosters"] == "nflverse_trades"
    assert first_by_group["nflverse.games"] == "nflverse_games"


def test_seasonal_endpoints_declare_required_path_season():
    raw = _raw_spec()
    seasonal = {"nflverse_rosters", "nflverse_injuries", "nflverse_depth_charts"}
    for ep in raw["endpoints"]:
        if ep["name"] in seasonal:
            assert "{season}" in ep["path"]
            params = {p["name"]: p for p in ep.get("params", [])}
            assert "season" in params
            assert params["season"]["in"] == "path"
            assert params["season"]["required"] is True
            assert params["season"]["type"] == "integer"
            assert ep["examples"][0]["params"]["season"] in (2024, 2025)


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_teams_csv_live(nflverse_server):
    try:
        rows = _payload(await nflverse_server.call_tool("nflverse_teams", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"nflverse unavailable: {e}")
    assert len(rows) > 500
    r = rows[0]
    assert {"season", "team", "nfl", "espn", "pfr", "full", "location", "nickname"} <= set(r)
    assert isinstance(r["season"], str)


@pytest.mark.live
async def test_trades_csv_follows_github_release_redirect_live(nflverse_server):
    """GitHub release assets 302-redirect to objects.githubusercontent.com — confirms
    the releases base URL and redirect handling work end to end."""
    try:
        rows = _payload(await nflverse_server.call_tool("nflverse_trades", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"nflverse releases unavailable: {e}")
    assert len(rows) > 1000
    r = rows[0]
    assert {"trade_id", "season", "trade_date", "gave", "received", "pfr_name"} <= set(r)


@pytest.mark.live
async def test_games_closing_odds_and_sign_convention_live(nflverse_server):
    try:
        rows = _payload(await nflverse_server.call_tool("nflverse_games", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"nflverse games unavailable: {e}")
    assert len(rows) > 5000
    r = rows[0]
    assert {
        "game_id", "season", "game_type", "week", "gameday",
        "away_team", "home_team", "away_score", "home_score",
        "spread_line", "total_line", "roof", "surface",
    } <= set(r)
    assert r["game_id"] == "1999_01_MIN_ATL"
    # Home underdog ATL (+4) is stored as -4 in nflverse's home-favoured-positive convention.
    assert float(r["spread_line"]) < 0
