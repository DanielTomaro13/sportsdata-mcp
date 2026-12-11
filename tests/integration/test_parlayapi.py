"""Exercise the keyless provider against compact, fictional response fixtures."""
import json

import httpx
import pytest
from fastmcp.exceptions import ToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server


@pytest.fixture
async def server():
    mcp, registry = build_server(Config(enabled_groups=["parlayapi.public"]))
    try:
        yield mcp
    finally:
        await registry.aclose()


def payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


@pytest.mark.parametrize("events", [
    [],
    [{"id": "demo-game", "home_team": "Home", "away_team": "Away", "bookmakers": [
        {"key": "demo", "markets": [{"key": "h2h", "last_update": "2026-01-05T19:00:00Z",
                                     "outcomes": [{"name": "Home", "price": -105}]}]}
    ]}],
])
async def test_nba_preview(server, respx_mock, events):
    fixture = {"demo": True, "sport_key": "basketball_nba", "events_returned": len(events), "events": events}
    route = respx_mock.get("https://parlay-api.com/v1/try/basketball_nba/odds").mock(
        return_value=httpx.Response(200, json=fixture))
    answer = payload(await server.call_tool("parlayapi_nba_preview", {}))
    assert answer == fixture
    assert route.call_count == 1
    assert "authorization" not in route.calls.last.request.headers
    assert "x-api-key" not in route.calls.last.request.headers


async def test_scoped_archive(server, respx_mock):
    query = {"sport_key": "basketball_nba", "source": "draftkings_an"}
    fixture = {
        "filters_applied": query,
        "summary": {"total_rows": 2, "earliest_date": "2026-01-02", "latest_date": "2026-01-05"},
        "by_sport": [], "by_source": [], "unavailable_metrics": {"cross_source": "Unavailable for this scope."},
    }
    route = respx_mock.get("https://parlay-api.com/v1/historical/coverage", params=query).mock(
        return_value=httpx.Response(200, json=fixture))
    assert payload(await server.call_tool("parlayapi_archive_coverage", query)) == fixture
    assert route.call_count == 1
    request = route.calls.last.request
    assert dict(request.url.params) == query
    assert "authorization" not in request.headers and "x-api-key" not in request.headers


async def test_preview_refusal_preserves_failure(server, respx_mock):
    route = respx_mock.get("https://parlay-api.com/v1/try/basketball_nba/odds").mock(
        return_value=httpx.Response(429, json={"detail": "Rate limit exceeded"}))
    with pytest.raises(ToolError, match="429|rate.limit"):
        await server.call_tool("parlayapi_nba_preview", {})
    assert route.call_count == 1
