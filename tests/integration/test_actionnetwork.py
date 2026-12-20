"""Action Network (api.actionnetwork.com/web) — registration (offline) + live probes.

Public keyless multi-book US odds aggregator plus public betting ticket/money splits.
Offline tests pin the browser headers required by the edge, the 10-league enum, and
the exclusion of the 404 `/v1/futures/{league}` path.

Run the live tests with::

    pytest -m live tests/integration/test_actionnetwork.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/actionnetwork.yaml"
_EXPECTED_TOOLS = {
    "actionnetwork_books",
    "actionnetwork_scoreboard",
    "actionnetwork_public_betting",
}
_EXPECTED_LEAGUES = [
    "nfl",
    "nba",
    "mlb",
    "nhl",
    "ncaaf",
    "ncaab",
    "wnba",
    "soccer",
    "ufc",
    "golf",
]


@pytest.fixture
async def an_server():
    mcp, reg = build_server(Config(enabled_groups=["actionnetwork.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(an_server):
    names = {t.name for t in await an_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_provider_flags_and_browser_headers():
    spec = load_spec(_SPEC_PATH)
    provider = spec.provider
    assert provider.id == "actionnetwork"
    assert provider.requires_user_key is False
    assert provider.shapes_verified is True

    headers = provider.default_headers
    assert "Chrome" in headers.get("User-Agent", "")
    assert headers.get("Origin") == "https://www.actionnetwork.com"
    assert headers.get("Referer") == "https://www.actionnetwork.com/"
    assert "application/json" in headers.get("Accept", "")


def test_league_enum_and_no_dead_futures_endpoint():
    spec = load_spec(_SPEC_PATH)
    paths = [ep.path for ep in spec.endpoints]
    assert not any("futures" in p for p in paths), "/v1/futures/{league} 404s and must stay excluded"

    for name in ("actionnetwork_scoreboard", "actionnetwork_public_betting"):
        ep = next(e for e in spec.endpoints if e.name == name)
        league_param = next(p for p in ep.params if p.name == "league")
        assert league_param.in_ == "path"
        assert league_param.required is True
        assert league_param.enum == _EXPECTED_LEAGUES


def test_books_is_first_in_group_for_schedule_independent_probe():
    spec = load_spec(_SPEC_PATH)
    odds_eps = [ep for ep in spec.endpoints if ep.group == "actionnetwork.odds"]
    assert odds_eps[0].name == "actionnetwork_books"
    assert odds_eps[0].examples and odds_eps[0].examples[0].params == {}


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_books_catalogue_live(an_server):
    try:
        res = await an_server.call_tool("actionnetwork_books", {})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Action Network API unavailable: {e}")
    data = _payload(res)
    assert "books" in data and len(data["books"]) > 50
    book_ids = {b["id"] for b in data["books"]}
    # Core documented benchmark & US sportsbook ids
    assert {15, 30, 68, 69, 75, 79, 123} <= book_ids


@pytest.mark.live
async def test_scoreboard_nba_live(an_server):
    try:
        res = await an_server.call_tool(
            "actionnetwork_scoreboard",
            {"league": "nba", "bookIds": "15,30,68,69,75,123,79", "periods": "event"},
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Action Network API unavailable: {e}")
    data = _payload(res)
    assert {"league", "games", "market_rules", "content_live_count"} <= set(data)
    assert isinstance(data["games"], list)


@pytest.mark.live
async def test_public_betting_nba_live(an_server):
    try:
        res = await an_server.call_tool(
            "actionnetwork_public_betting",
            {"league": "nba", "bookIds": "15", "periods": "event"},
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"Action Network API unavailable: {e}")
    data = _payload(res)
    assert {"league", "games", "market_rules", "content_live_count"} <= set(data)
    assert isinstance(data["games"], list)
