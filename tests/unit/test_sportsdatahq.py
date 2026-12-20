"""Offline request-shape and auth-refusal tests for the SportsDataHQ spec."""

from __future__ import annotations

import json

import httpx
import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server


async def test_sportsdatahq_post_body_and_wire_names(monkeypatch):
    """date_from/date_to must serialize as `from`/`to` in the POST JSON body alongside x-api-key."""
    monkeypatch.setenv("SPORTSDATAHQ_API_KEY", "test-sdhq-key")
    seen: list[tuple[str, str, dict, str | None]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, str(req.url), json.loads(req.content), req.headers.get("x-api-key")))
        return httpx.Response(200, json={"games": []}, headers={"content-type": "application/json"})

    mcp, reg = build_server(Config(enabled_groups=["sportsdatahq.nhl"]))
    try:
        reg.http_clients[0]._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        await mcp.call_tool(
            "sportsdatahq_nhl_get_schedule",
            {"date_from": "2026-12-20", "date_to": "2026-12-27", "league": "pwhl"},
        )
    finally:
        await reg.aclose()

    assert len(seen) == 1
    method, url, body, api_key = seen[0]
    assert method == "POST"
    assert url == "https://api.sportsdatahq.com/v1/nhl/get_schedule"
    assert body == {"from": "2026-12-20", "to": "2026-12-27", "league": "pwhl"}
    assert api_key == "test-sdhq-key"


async def test_sportsdatahq_keyless_401_names_env_var(monkeypatch):
    """With optional: true, keyless calls hit the upstream and surface 401 as AUTH_REQUIRED."""
    monkeypatch.delenv("SPORTSDATAHQ_API_KEY", raising=False)
    called = False

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        assert "x-api-key" not in req.headers
        return httpx.Response(
            401,
            json={"error": "Missing API key. Pass via x-api-key header."},
            headers={"content-type": "application/json"},
        )

    mcp, reg = build_server(Config(enabled_groups=["sportsdatahq.nhl"]))
    try:
        reg.http_clients[0]._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with pytest.raises(MCPToolError) as exc:
            await mcp.call_tool("sportsdatahq_nhl_get_schedule", {"days": 1})
    finally:
        await reg.aclose()

    assert called is True
    assert "SPORTSDATAHQ_API_KEY" in str(exc.value)
    assert "Missing API key" in str(exc.value)
