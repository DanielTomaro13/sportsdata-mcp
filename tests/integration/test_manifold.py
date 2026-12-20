"""Manifold Markets (api.manifold.markets/v0) — registration (offline) + live probes.

Public prediction-market read API: no auth, no key, no geo-gating. Offline tests pin
spec metadata, required path parameters, the current api.manifold.markets host (not the
legacy manifold.markets/api host), and compact defaults. Live tests probe markets,
search + drilldown by id/slug/positions, and the public bet tape.

Run the live tests with::

    pytest -m live tests/integration/test_manifold.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/manifold.yaml"
_EXPECTED_TOOLS = {
    "manifold_markets",
    "manifold_search_markets",
    "manifold_market",
    "manifold_market_by_slug",
    "manifold_groups",
    "manifold_bets",
    "manifold_positions",
}


@pytest.fixture
async def manifold_server():
    mcp, reg = build_server(Config(enabled_groups=["manifold.*"]))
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


async def test_manifold_tools_registered(manifold_server):
    names = {t.name for t in await manifold_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_manifold_spec_invariants():
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "manifold"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://api.manifold.markets/v0"
    assert spec.provider.auth["default"].type == "none"

    by_name = {ep.name: ep for ep in spec.endpoints}
    assert set(by_name) == _EXPECTED_TOOLS

    # Compact default limits keep list responses well within context windows.
    for tool_name in ("manifold_markets", "manifold_search_markets", "manifold_bets"):
        limit_param = next(p for p in by_name[tool_name].params if p.name == "limit")
        assert isinstance(limit_param.default, int) and 1 <= limit_param.default <= 50


async def test_manifold_path_params_are_required(manifold_server):
    tools = {t.name: t for t in await manifold_server.list_tools()}
    assert "marketId" in tools["manifold_market"].parameters.get("required", [])
    assert "slug" in tools["manifold_market_by_slug"].parameters.get("required", [])
    assert "marketId" in tools["manifold_positions"].parameters.get("required", [])


# ─── live: api.manifold.markets/v0 ──────────────────────────────────────


@pytest.mark.live
async def test_markets_and_detail_drilldown_live(manifold_server):
    """Fetch recent markets, then drill into the first one by id, slug, and positions."""
    try:
        markets = _payload(await manifold_server.call_tool("manifold_markets", {"limit": 5}))
        if not markets:
            pytest.skip("manifold returned an empty market list")
        first = markets[0]
        market_id = first["id"]
        slug = first["slug"]
        by_id = _payload(await manifold_server.call_tool("manifold_market", {"marketId": market_id}))
        by_slug = _payload(await manifold_server.call_tool("manifold_market_by_slug", {"slug": slug}))
        positions = _payload(
            await manifold_server.call_tool("manifold_positions", {"marketId": market_id, "top": 5})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"manifold unavailable: {e}")

    assert isinstance(markets, list) and len(markets) <= 5
    assert {"id", "question", "slug", "outcomeType", "volume"} <= set(first)
    assert by_id["id"] == market_id
    assert by_slug["id"] == market_id
    assert isinstance(positions, list)


@pytest.mark.live
async def test_search_markets_nba_live(manifold_server):
    """Keyword search ranked by 24-hour volume returns a top-level list of markets."""
    try:
        results = _payload(
            await manifold_server.call_tool(
                "manifold_search_markets",
                {"term": "NBA", "sort": "24-hour-vol", "limit": 5},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"manifold unavailable: {e}")

    assert isinstance(results, list)
    if not results:
        pytest.skip("no NBA markets matched search right now")
    assert {"id", "question", "slug", "outcomeType", "volume"} <= set(results[0])


@pytest.mark.live
async def test_bets_and_groups_live(manifold_server):
    """Public bet tape carries probability ticks; topic groups carry ids and slugs."""
    try:
        bets = _payload(await manifold_server.call_tool("manifold_bets", {"limit": 5}))
        groups = _payload(await manifold_server.call_tool("manifold_groups", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"manifold unavailable: {e}")

    assert isinstance(bets, list) and bets
    assert {"id", "contractId", "amount", "outcome", "probBefore", "probAfter", "createdTime"} <= set(bets[0])
    # Timestamps are Unix milliseconds (13 digits in modern epochs).
    assert bets[0]["createdTime"] > 1_000_000_000_000

    assert isinstance(groups, list) and groups
    assert {"id", "slug", "name", "totalMembers"} <= set(groups[0])
