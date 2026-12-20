"""SX Bet (api.sx.bet) — registration (offline) + live probes.

Public keyless on-chain P2P sports betting exchange. Offline tests pin the
`leagueId` requirement on `/fixture/active`, the plural `sportIds` query parameter
on `/markets/active`, and the exclusion of the deprecated V2 `/orders` endpoint.

Run the live tests with::

    pytest -m live tests/integration/test_sxbet.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/sxbet.yaml"
_EXPECTED_TOOLS = {
    "sxbet_sports",
    "sxbet_leagues",
    "sxbet_fixtures",
    "sxbet_markets_active",
    "sxbet_markets_popular",
    "sxbet_trades",
}


@pytest.fixture
async def sx_server():
    mcp, reg = build_server(Config(enabled_groups=["sxbet.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(sx_server):
    names = {t.name for t in await sx_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_provider_flags_and_no_deprecated_orders_v2():
    spec = load_spec(_SPEC_PATH)
    provider = spec.provider
    assert provider.id == "sxbet"
    assert provider.requires_user_key is False
    assert provider.shapes_verified is True
    assert provider.base_urls["default"] == "https://api.sx.bet"

    paths = [ep.path for ep in spec.endpoints]
    assert "/orders" not in paths, "OrderBook V2 (/orders) returns HTTP 400 and must stay excluded"


def test_fixtures_requires_league_id_not_sport_id():
    """Passing sportId instead of leagueId to /fixture/active returns HTTP 400."""
    spec = load_spec(_SPEC_PATH)
    fixtures = next(ep for ep in spec.endpoints if ep.name == "sxbet_fixtures")
    param_by_name = {p.name: p for p in fixtures.params}
    assert "leagueId" in param_by_name
    assert "sportId" not in param_by_name
    assert param_by_name["leagueId"].type == "integer"
    assert param_by_name["leagueId"].required is True


def test_markets_active_uses_plural_sport_ids_and_groups_lead_with_probes():
    spec = load_spec(_SPEC_PATH)
    markets = next(ep for ep in spec.endpoints if ep.name == "sxbet_markets_active")
    assert any(p.name == "sportIds" for p in markets.params)

    by_group: dict[str, list] = {}
    for ep in spec.endpoints:
        by_group.setdefault(ep.group, []).append(ep)
    assert set(by_group) == {"sxbet.reference", "sxbet.markets"}
    for group, eps in by_group.items():
        first = eps[0]
        assert first.method == "GET", f"{group} should lead with a GET endpoint"
        assert first.examples, f"{group} leading endpoint {first.name} must carry an example"


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_sports_and_leagues_live(sx_server):
    try:
        sports_res = await sx_server.call_tool("sxbet_sports", {})
        leagues_res = await sx_server.call_tool("sxbet_leagues", {"sportId": 1})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"SX Bet API unavailable: {e}")

    sports_body = _payload(sports_res)
    assert sports_body["status"] == "success"
    assert sports_body["data"]
    assert {"sportId", "label"} <= set(sports_body["data"][0])

    leagues_body = _payload(leagues_res)
    assert leagues_body["status"] == "success"
    assert leagues_body["data"]
    assert {"leagueId", "label", "sportId", "active"} <= set(leagues_body["data"][0])


@pytest.mark.live
async def test_markets_active_live(sx_server):
    try:
        res = await sx_server.call_tool("sxbet_markets_active", {"sportIds": "1", "pageSize": 5})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"SX Bet API unavailable: {e}")
    body = _payload(res)
    assert body["status"] == "success"
    assert isinstance(body["data"], dict)
    assert "markets" in body["data"]


@pytest.mark.live
async def test_trades_public_live(sx_server):
    try:
        res = await sx_server.call_tool("sxbet_trades", {"perPage": 5})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"SX Bet API unavailable: {e}")
    body = _payload(res)
    assert body["status"] == "success"
    assert isinstance(body["data"], dict)
    assert "trades" in body["data"]
