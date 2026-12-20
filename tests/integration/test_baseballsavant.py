"""Baseball Savant / MLB Statcast — offline spec invariants + live CSV probes.

Six official MLB Statcast leaderboards served as CSV (`csv=true`) and decoded into
JSON row arrays by the engine: expected statistics, exit velocity & barrels, pitch
arsenal stats, Outs Above Average, sprint speed, and percentile rankings.

Run the live tests with::

    pytest -m live tests/integration/test_baseballsavant.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/baseballsavant.yaml"
SEASON = 2025  # Completed MLB season — stable, schedule-independent seed

EXPECTED_TOOLS = {
    "baseballsavant_expected_stats",
    "baseballsavant_exit_velo_barrels",
    "baseballsavant_pitch_arsenal",
    "baseballsavant_outs_above_average",
    "baseballsavant_sprint_speed",
    "baseballsavant_percentile_rankings",
}


@pytest.fixture
async def savant_server():
    mcp, reg = build_server(Config(enabled_groups=["baseballsavant.*"]))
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


async def test_all_tools_registered(savant_server):
    names = {t.name for t in await savant_server.list_tools()}
    assert EXPECTED_TOOLS <= names


def test_provider_is_keyless_and_verified():
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "baseballsavant"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True


def test_every_endpoint_is_csv_with_csv_true_default():
    """Without csv=true Baseball Savant returns HTML instead of CSV."""
    spec = load_spec(SPEC_PATH)
    assert len(spec.endpoints) == len(EXPECTED_TOOLS)
    for ep in spec.endpoints:
        assert ep.response_format == "csv", f"{ep.name} must declare response_format: csv"
        csv_param = next((p for p in ep.params if p.name == "csv"), None)
        assert csv_param is not None, f"{ep.name} missing csv query param"
        assert csv_param.default == "true", f"{ep.name} csv param must default to 'true'"


def test_oaa_type_default_is_capitalized():
    """Savant's outs_above_average expects capitalized 'Fielder', not 'fielder'."""
    spec = load_spec(SPEC_PATH)
    oaa = next(ep for ep in spec.endpoints if ep.name == "baseballsavant_outs_above_average")
    type_param = next(p for p in oaa.params if p.name == "type")
    assert type_param.default == "Fielder"
    assert "Fielder" in (type_param.enum or [])


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_expected_stats_live(savant_server):
    try:
        rows = _payload(
            await savant_server.call_tool(
                "baseballsavant_expected_stats",
                {"type": "batter", "year": SEASON, "min": "q", "csv": "true"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Baseball Savant unavailable: {e}")
    assert len(rows) > 100
    r = rows[0]
    assert {"player_id", "year", "pa", "ba", "est_ba", "slg", "est_slg", "woba", "est_woba"} <= set(r)
    assert isinstance(r["player_id"], str)
    assert int(r["player_id"]) > 0
    # UTF-8 BOM must not leak into the first column name.
    assert not next(iter(r)).startswith("\ufeff")


@pytest.mark.live
async def test_exit_velo_barrels_live(savant_server):
    try:
        rows = _payload(
            await savant_server.call_tool(
                "baseballsavant_exit_velo_barrels",
                {"type": "batter", "year": SEASON, "min": "q", "csv": "true"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Baseball Savant unavailable: {e}")
    assert len(rows) > 100
    r = rows[0]
    assert {"player_id", "attempts", "avg_hit_speed", "max_hit_speed", "barrels", "brl_percent"} <= set(r)
    assert float(r["avg_hit_speed"]) > 70.0


@pytest.mark.live
async def test_sprint_speed_live(savant_server):
    try:
        rows = _payload(
            await savant_server.call_tool(
                "baseballsavant_sprint_speed",
                {"year": SEASON, "min": "10", "csv": "true"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Baseball Savant unavailable: {e}")
    assert len(rows) > 200
    r = rows[0]
    assert {"player_id", "team_id", "team", "sprint_speed", "hp_to_1b", "bolts"} <= set(r)
    assert 20.0 <= float(r["sprint_speed"]) <= 35.0
