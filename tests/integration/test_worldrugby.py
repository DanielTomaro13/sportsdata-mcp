"""World Rugby (world.rugby PulseLive API) — registration (offline) + live probes.

Official PulseLive REST backend for World Rugby (api.wr-rims-prod.pulselive.com/rugby/v3):
keyless, global, not geo-blocked, gated on Origin/Referer browser headers.

Run the live tests with::

    pytest -m live tests/integration/test_worldrugby.py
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

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/worldrugby.yaml"
_EXPECTED_TOOLS = {
    "worldrugby_rankings",
    "worldrugby_matches",
    "worldrugby_match_summary",
    "worldrugby_events",
    "worldrugby_teams",
}
# Completed fixture live-verified 2026-12-20; UUID string id (never an int).
SAMPLE_MATCH_ID = "486c6920-46ee-4205-ae94-f75554a2b35c"


@pytest.fixture
async def worldrugby_server():
    mcp, reg = build_server(Config(enabled_groups=["worldrugby.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


def _raw_spec() -> dict:
    return yaml.safe_load(_SPEC_PATH.read_text())


# ─── offline ────────────────────────────────────────────────────────────


async def test_tools_registered(worldrugby_server):
    names = {t.name for t in await worldrugby_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_provider_flags_and_required_headers():
    """World Rugby is keyless, live-verified, and requires Origin/Referer headers."""
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "worldrugby"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True

    headers = spec.provider.default_headers
    assert headers.get("Origin") == "https://www.world.rugby"
    assert headers.get("Referer") == "https://www.world.rugby/"
    assert headers.get("Accept") == "application/json"
    assert "Chrome" in headers.get("User-Agent", "")


async def test_rankings_param_schema(worldrugby_server):
    tools = {t.name: t for t in await worldrugby_server.list_tools()}
    rankings = tools["worldrugby_rankings"]
    assert "type" in (rankings.parameters.get("required") or [])
    type_prop = str((rankings.parameters.get("properties") or {}).get("type", {}))
    assert "mru" in type_prop and "wru" in type_prop


def test_matches_example_uses_relative_date_tokens():
    """Default match probe must use {{today...}} tokens so it never rots."""
    raw = _raw_spec()
    matches_ep = next(ep for ep in raw["endpoints"] if ep["name"] == "worldrugby_matches")
    first_params = matches_ep["examples"][0]["params"]
    assert "{{today" in str(first_params["startDate"])
    assert "{{today" in str(first_params["endDate"])


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_rankings_live(worldrugby_server):
    """Current and historical Men's Rugby Union rankings return full ranked entries."""
    try:
        current = _payload(await worldrugby_server.call_tool("worldrugby_rankings", {"type": "mru"}))
        historical = _payload(
            await worldrugby_server.call_tool("worldrugby_rankings", {"type": "mru", "date": "2024-11-01"})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"World Rugby API unavailable: {e}")

    assert {"label", "entries", "effective"} <= set(current)
    assert len(current["entries"]) >= 50
    top = current["entries"][0]
    assert top["pos"] == 1
    assert {"team", "pts", "pos", "previousPts", "previousPos"} <= set(top)
    assert {"id", "name", "abbreviation", "countryCode"} <= set(top["team"])
    assert {"label", "millis"} <= set(current["effective"])

    assert historical["entries"] and historical["entries"][0]["pos"] == 1


@pytest.mark.live
async def test_events_and_teams_catalogues_live(worldrugby_server):
    """Paginated event and team catalogues return PulseLive {pageInfo, content} envelopes."""
    try:
        events = _payload(await worldrugby_server.call_tool("worldrugby_events", {"pageSize": 5, "page": 0}))
        teams = _payload(await worldrugby_server.call_tool("worldrugby_teams", {"pageSize": 5, "page": 0}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"World Rugby API unavailable: {e}")

    assert {"pageInfo", "content"} <= set(events)
    assert len(events["content"]) == 5
    assert {"id", "label", "sport", "start", "end"} <= set(events["content"][0])

    assert {"pageInfo", "content"} <= set(teams)
    assert len(teams["content"]) == 5
    # /team stores names inside `naming[]`, not top-level `name`.
    assert {"id", "sport", "type", "countryCode", "naming"} <= set(teams["content"][0])


@pytest.mark.live
async def test_match_summary_live(worldrugby_server):
    """A completed fixture summary returns match detail, both team blocks, and officials."""
    try:
        summary = _payload(
            await worldrugby_server.call_tool("worldrugby_match_summary", {"matchId": SAMPLE_MATCH_ID})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"World Rugby API unavailable: {e}")

    assert {"match", "teams", "officials", "motm", "mascots"} <= set(summary)
    assert summary["match"]["matchId"] == SAMPLE_MATCH_ID
    assert isinstance(summary["teams"], list) and len(summary["teams"]) == 2
    assert {"teamList", "scoring", "disciplinary"} <= set(summary["teams"][0])
