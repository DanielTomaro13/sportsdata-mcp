"""Smarkets Exchange (api.smarkets.com/v3) — registration (offline) + live probes.

UK/EU betting and prediction-market exchange with a public, keyless REST v3 read
surface. The offline tests pin the two sharp-edged Smarkets quirks that break naive
wrappers: `/events/{event_id}/markets/` rejects `?limit=` with HTTP 400, and
`/markets/{market_id}/quotes/` reports prices in implied-probability basis points
(0-10000) and quantities in 1/10000ths of currency payout.

Run the live tests with::

    pytest -m live tests/integration/test_smarkets.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/smarkets.yaml"
_EXPECTED_TOOLS = {
    "smarkets_events",
    "smarkets_popular_events",
    "smarkets_event_markets",
    "smarkets_market_contracts",
    "smarkets_market_quotes",
    "smarkets_market_volumes",
}


@pytest.fixture
async def smarkets_server():
    mcp, reg = build_server(Config(enabled_groups=["smarkets.*"]))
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


async def test_tools_registered(smarkets_server):
    names = {t.name for t in await smarkets_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_spec_metadata_and_trailing_slashes():
    spec = load_spec(_SPEC_PATH)
    p = spec.provider
    assert p.id == "smarkets"
    assert p.requires_user_key is False
    assert p.shapes_verified is True
    assert p.base_urls["default"] == "https://api.smarkets.com/v3"
    for ep in spec.endpoints:
        assert ep.path.endswith("/"), f"{ep.name}: Smarkets v3 paths should keep trailing slash"


def test_event_markets_does_not_declare_limit_param():
    """Smarkets returns HTTP 400 (`Unknown query string properties: limit`) if `?limit=`
    is sent to `/events/{event_id}/markets/` — pinned so nobody adds it back."""
    spec = load_spec(_SPEC_PATH)
    markets_ep = next(ep for ep in spec.endpoints if ep.name == "smarkets_event_markets")
    param_names = {p.name for p in markets_ep.params}
    assert "limit" not in param_names


def test_quotes_documents_basis_points_and_quantity_units():
    """Smarkets quotes are 0-10000 probability basis points and 1/10000th currency
    payout quantities — both must be surfaced where the model reads tool descriptions."""
    spec = load_spec(_SPEC_PATH)
    quotes_ep = next(ep for ep in spec.endpoints if ep.name == "smarkets_market_quotes")
    hint = (quotes_ep.response_hint or "").lower()
    assert "basis points" in hint
    assert "10000" in hint
    assert "1/10000" in hint or "divide by 10000" in hint


def test_every_group_starts_with_schedule_independent_example():
    spec = load_spec(_SPEC_PATH)
    first_by_group = {}
    for ep in spec.endpoints:
        first_by_group.setdefault(ep.group, ep)

    assert set(first_by_group) == {"smarkets.exchange"}
    for group, ep in first_by_group.items():
        assert ep.examples, f"{group}: first endpoint {ep.name} has no example"
        assert not any(p.in_ == "path" and p.required for p in ep.params), (
            f"{group}: first endpoint {ep.name} requires a path param"
        )


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_events_live(smarkets_server):
    try:
        res = await smarkets_server.call_tool("smarkets_events", {"state": "upcoming", "limit": 5})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Smarkets API unavailable: {e}")
    data = _payload(res)
    assert {"events", "pagination"} <= set(data)
    assert data["events"], "expected upcoming events from Smarkets"
    assert {"id", "name", "slug", "full_slug", "bettable"} <= set(data["events"][0])


@pytest.mark.live
async def test_popular_football_and_market_chain_live(smarkets_server):
    """Walk popular football event_ids -> event markets -> contracts -> quotes -> volumes
    dynamically so the probe never relies on an expiring hardcoded event id."""
    try:
        pop = _payload(
            await smarkets_server.call_tool("smarkets_popular_events", {"sport": "football"})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Smarkets API unavailable: {e}")

    event_ids = pop.get("popular_event_ids") or []
    assert isinstance(event_ids, list)
    if not event_ids:
        pytest.skip("no popular football event ids right now")

    event_id = str(event_ids[0])
    markets_data = _payload(
        await smarkets_server.call_tool("smarkets_event_markets", {"event_id": event_id})
    )
    markets = markets_data.get("markets") or []
    if not markets:
        pytest.skip(f"popular Smarkets event {event_id} has no open markets right now")

    assert {"id", "name", "event_id", "market_type", "state"} <= set(markets[0])
    market_id = str(markets[0]["id"])

    contracts_data = _payload(
        await smarkets_server.call_tool("smarkets_market_contracts", {"market_id": market_id})
    )
    contracts = contracts_data.get("contracts") or []
    assert contracts
    assert {"id", "name", "contract_type"} <= set(contracts[0])

    quotes = _payload(
        await smarkets_server.call_tool("smarkets_market_quotes", {"market_id": market_id})
    )
    assert isinstance(quotes, dict) and quotes
    first_quote = next(iter(quotes.values()))
    assert {"bids", "offers"} <= set(first_quote)

    volumes_data = _payload(
        await smarkets_server.call_tool("smarkets_market_volumes", {"market_id": market_id})
    )
    assert "volumes" in volumes_data
    if volumes_data["volumes"]:
        assert {"market_id", "volume", "double_stake_volume"} <= set(volumes_data["volumes"][0])
