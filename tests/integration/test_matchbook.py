"""Matchbook Exchange (api.matchbook.com/edge/rest) — registration (offline) + live probes.

Peer-to-peer betting exchange with a public, keyless read-only Edge REST surface.
The offline tests pin the header requirements (`Accept` + `User-Agent`), the
snake_case -> hyphenated `api_name` query parameter mappings, and the schedule-
independent group probe seeds.

Run the live tests with::

    pytest -m live tests/integration/test_matchbook.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.registry import _build_query
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/matchbook.yaml"
_EXPECTED_TOOLS = {
    "matchbook_sports",
    "matchbook_navigation",
    "matchbook_events",
    "matchbook_event",
    "matchbook_event_markets",
    "matchbook_market",
}


@pytest.fixture
async def matchbook_server():
    mcp, reg = build_server(Config(enabled_groups=["matchbook.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        d = result.structured_content
        return d["result"] if set(d) == {"result"} else d
    return json.loads(result.content[0].text)


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(matchbook_server):
    names = {t.name for t in await matchbook_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_spec_metadata_and_required_headers():
    spec = load_spec(_SPEC_PATH)
    p = spec.provider
    assert p.id == "matchbook"
    assert p.requires_user_key is False
    assert p.shapes_verified is True
    assert p.base_urls["default"] == "https://api.matchbook.com/edge/rest"
    assert p.default_headers.get("Accept") == "application/json"
    assert p.default_headers.get("User-Agent"), "Matchbook requires an explicit User-Agent header"


def test_hyphenated_query_params_map_via_api_name():
    """Matchbook expects hyphenated query params (`per-page`, `exchange-type`, etc.)
    while MCP tool parameters must be valid snake_case Python identifiers."""
    spec = load_spec(_SPEC_PATH)
    by_name = {ep.name: ep for ep in spec.endpoints}
    events = by_name["matchbook_events"]

    query = _build_query(
        events,
        {
            "offset": 0,
            "per_page": 5,
            "sport_ids": ["15"],
            "states": "open",
            "exchange_type": "back-lay",
            "odds_type": "DECIMAL",
            "include_prices": True,
            "price_depth": 3,
        },
    )
    assert query["per-page"] == 5
    assert query["sport-ids"] == "15"
    assert query["exchange-type"] == "back-lay"
    assert query["odds-type"] == "DECIMAL"
    assert query["include-prices"] is True
    assert query["price-depth"] == 3
    assert "per_page" not in query
    assert "exchange_type" not in query


def test_every_group_starts_with_schedule_independent_example():
    """Doctor probes the first endpoint in each group using examples[0]; keep it
    free of required path params so probes never depend on ephemeral event ids."""
    spec = load_spec(_SPEC_PATH)
    first_by_group = {}
    for ep in spec.endpoints:
        first_by_group.setdefault(ep.group, ep)

    assert set(first_by_group) == {"matchbook.reference", "matchbook.exchange"}
    for group, ep in first_by_group.items():
        assert ep.examples, f"{group}: first endpoint {ep.name} has no example"
        assert not any(p.in_ == "path" and p.required for p in ep.params), (
            f"{group}: first endpoint {ep.name} requires a path param"
        )


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_sports_lookup_live(matchbook_server):
    try:
        res = await matchbook_server.call_tool(
            "matchbook_sports",
            {"offset": 0, "per_page": 20, "order": "name asc", "status": "active"},
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Matchbook API unavailable: {e}")
    data = _payload(res)
    assert {"total", "per-page", "offset", "sports"} <= set(data)
    assert data["sports"], "expected active sports from Matchbook"
    assert {"id", "name", "type", "url-name"} <= set(data["sports"][0])


@pytest.mark.live
async def test_navigation_live(matchbook_server):
    try:
        res = await matchbook_server.call_tool("matchbook_navigation", {"offset": 0, "per_page": 20})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Matchbook API unavailable: {e}")
    trees = _payload(res)
    assert isinstance(trees, list) and trees
    assert {"tree-id", "id", "url-name", "meta-tags", "name"} <= set(trees[0])


@pytest.mark.live
async def test_events_and_market_drilldown_live(matchbook_server):
    """Walk events -> event detail -> event markets -> single market using a live
    event id so the test never hardcodes an expiring fixture."""
    try:
        res = await matchbook_server.call_tool(
            "matchbook_events",
            {
                "offset": 0,
                "per_page": 5,
                "states": "open",
                "exchange_type": "back-lay",
                "odds_type": "DECIMAL",
                "include_prices": True,
                "price_depth": 3,
            },
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Matchbook API unavailable: {e}")

    data = _payload(res)
    assert {"offset", "per-page", "total", "events"} <= set(data)
    events = data["events"]
    if not events:
        pytest.skip("no open Matchbook events right now")

    ev = events[0]
    assert {"id", "name", "sport-id", "start", "status", "markets"} <= set(ev)
    event_id = ev["id"]

    detail = _payload(await matchbook_server.call_tool("matchbook_event", {"event_id": event_id}))
    assert detail["id"] == event_id

    markets_resp = _payload(
        await matchbook_server.call_tool("matchbook_event_markets", {"event_id": event_id})
    )
    assert {"markets", "offset", "total", "per-page"} <= set(markets_resp)
    if not markets_resp["markets"]:
        pytest.skip("selected Matchbook event has no open markets right now")

    market_id = markets_resp["markets"][0]["id"]
    market = _payload(
        await matchbook_server.call_tool(
            "matchbook_market",
            {"event_id": event_id, "market_id": market_id},
        )
    )
    assert market["id"] == market_id
    assert "runners" in market
