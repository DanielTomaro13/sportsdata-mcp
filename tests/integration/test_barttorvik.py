"""BartTorvik T-Rank (barttorvik.com) — registration (offline) + live probes.

NCAA Division I men's basketball tempo-free efficiency ratings, Four Factors,
and NCAA Tournament team sheets — free and keyless.

Run the live tests with::

    pytest -m live tests/integration/test_barttorvik.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import pytest_asyncio
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/barttorvik.yaml"
SEASON_YEAR = 2025  # 2024-25 season — completed, frozen shape


@pytest_asyncio.fixture(loop_scope="function")
async def barttorvik_server():
    mcp, reg = build_server(Config(enabled_groups=["barttorvik.*"]))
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


async def test_tools_registered(barttorvik_server):
    names = {t.name for t in await barttorvik_server.list_tools()}
    assert {
        "barttorvik_four_factors",
        "barttorvik_team_results",
        "barttorvik_teamsheets",
    } <= names


def test_spec_metadata_and_invariants():
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "barttorvik"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True

    # Chrome-like User-Agent is required so Cloudflare serves static files cleanly.
    ua = spec.provider.default_headers.get("User-Agent", "")
    assert "Mozilla/5.0" in ua and "Chrome/" in ua

    by_name = {ep.name: ep for ep in spec.endpoints}
    assert by_name["barttorvik_four_factors"].response_format == "csv"
    assert by_name["barttorvik_team_results"].response_format == "csv"
    assert by_name["barttorvik_teamsheets"].response_format == "json"

    # getadvstats.php serves a 405 Cloudflare challenge and must never be modelled.
    assert all("getadvstats" not in ep.path for ep in spec.endpoints)

    # First endpoint in the group must be a fast, schedule-independent GET with an example.
    first = spec.endpoints[0]
    assert first.method == "GET" and first.examples
    assert first.examples[0].params.get("year") == SEASON_YEAR


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_team_results_csv_live(barttorvik_server):
    try:
        rows = _payload(
            await barttorvik_server.call_tool("barttorvik_team_results", {"year": SEASON_YEAR})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"barttorvik unavailable: {e}")
    assert isinstance(rows, list)
    assert len(rows) >= 350, "D-I has ~364 teams in 2024-25"
    top = rows[0]
    assert {"rank", "team", "conf", "record", "adjoe", "adjde", "barthag", "WAB", "adjt"} <= set(top)
    assert top["rank"] == "1"
    assert float(top["adjoe"]) > 100.0
    assert 0.0 < float(top["barthag"]) < 1.0


@pytest.mark.live
async def test_four_factors_csv_live(barttorvik_server):
    try:
        rows = _payload(
            await barttorvik_server.call_tool("barttorvik_four_factors", {"year": SEASON_YEAR})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"barttorvik unavailable: {e}")
    assert isinstance(rows, list)
    assert len(rows) >= 350
    row = rows[0]
    assert {
        "TeamName", "eFG%", "eFG% Def", "FTR", "FTR Def", "OR%", "DR%", "TO%", "TO% Def.", "3P%"
    } <= set(row)
    assert 30.0 < float(row["eFG%"]) < 70.0


@pytest.mark.live
async def test_teamsheets_json_live(barttorvik_server):
    try:
        data = _payload(await barttorvik_server.call_tool("barttorvik_teamsheets", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"barttorvik unavailable: {e}")
    assert isinstance(data, list) and len(data) == 2
    rows_list, rows_by_team = data
    assert isinstance(rows_list, list) and len(rows_list) >= 350
    assert isinstance(rows_by_team, dict) and len(rows_by_team) == len(rows_list)
    sample = rows_list[0]
    assert isinstance(sample, list) and len(sample) == 10
    assert isinstance(sample[0], str)
    assert sample[0] in rows_by_team
