"""OWGR (apiweb.owgr.com) — registration (offline) + live probes.

Official World Golf Ranking public JSON API: no auth, no key, no geo-gating. Only
`/rankings/getRankings` is live (events, countries, and regions endpoints return 404
HTML pages and are intentionally omitted).

Run the live tests with::

    pytest -m live tests/integration/test_owgr.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/owgr.yaml"


@pytest.fixture
async def owgr_server():
    mcp, reg = build_server(Config(enabled_groups=["owgr.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        d = result.structured_content
        return d["result"] if set(d) == {"result"} else d
    return json.loads(result.content[0].text) if result.content else {}


# ─── offline ────────────────────────────────────────────────────────────


async def test_owgr_tool_registered(owgr_server):
    names = {t.name for t in await owgr_server.list_tools()}
    owgr_tools = {n for n in names if n.startswith("owgr_")}
    assert owgr_tools == {"owgr_rankings"}


def test_owgr_spec_invariants():
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "owgr"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://apiweb.owgr.com/api/owgr"
    assert spec.provider.auth["default"].type == "none"

    # Only the live-verified rankings route is exposed (dead 404 routes stay out).
    assert len(spec.endpoints) == 1
    ep = spec.endpoints[0]
    assert ep.name == "owgr_rankings"
    assert ep.group == "owgr.golf"
    assert ep.path == "/rankings/getRankings"
    assert ep.capabilities == ["sport.rankings"]

    params = {p.name: p for p in ep.params}
    assert set(params) == {"pageSize", "pageNumber", "regionId", "countryId"}
    assert params["pageNumber"].default == 1
    assert params["regionId"].default == 0
    assert params["countryId"].default == 0


# ─── live: apiweb.owgr.com ──────────────────────────────────────────────


@pytest.mark.live
async def test_rankings_top_25_live(owgr_server):
    """Unfiltered page 1 returns World No. 1 with points ledger and nested player/country/region."""
    try:
        data = _payload(
            await owgr_server.call_tool(
                "owgr_rankings",
                {"pageSize": 25, "pageNumber": 1, "regionId": 0, "countryId": 0},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"owgr unavailable: {e}")

    assert {"rankingsList", "totalNumberOfPages", "totalNumberOfRankings"} <= set(data)
    rows = data["rankingsList"]
    assert isinstance(rows, list) and len(rows) == 25

    top = rows[0]
    assert top["rank"] == 1
    assert {
        "id",
        "rank",
        "lastWeekRank",
        "endLastYearRank",
        "pointsAverage",
        "pointsTotal",
        "pointsWon",
        "pointsLost",
        "divisorActual",
        "divisorApplied",
        "isTied",
        "player",
    } <= set(top)
    assert top["pointsAverage"] > 0
    assert top["pointsLost"] <= 0, "OWGR reports rolling 2-year point decay as a non-positive number"
    assert 40 <= top["divisorApplied"] <= 52, "OWGR clamps applied divisor to [40, 52]"

    player = top["player"]
    assert {"id", "firstName", "lastName", "fullName", "country"} <= set(player)
    assert {"id", "name", "iocCode", "code2", "code3", "region"} <= set(player["country"])
    assert {"id", "name", "code"} <= set(player["country"]["region"])


@pytest.mark.live
async def test_rankings_pagination_and_country_filter_live(owgr_server):
    """Page 2 advances past page 1, and filtering by the top player's countryId narrows results."""
    try:
        page1 = _payload(
            await owgr_server.call_tool(
                "owgr_rankings",
                {"pageSize": 10, "pageNumber": 1, "regionId": 0, "countryId": 0},
            )
        )
        page2 = _payload(
            await owgr_server.call_tool(
                "owgr_rankings",
                {"pageSize": 10, "pageNumber": 2, "regionId": 0, "countryId": 0},
            )
        )
        country_id = page1["rankingsList"][0]["player"]["country"]["id"]
        filtered = _payload(
            await owgr_server.call_tool(
                "owgr_rankings",
                {"pageSize": 10, "pageNumber": 1, "regionId": 0, "countryId": country_id},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"owgr unavailable: {e}")

    assert page2["rankingsList"][0]["rank"] > page1["rankingsList"][0]["rank"]
    assert filtered["rankingsList"]
    assert all(r["player"]["country"]["id"] == country_id for r in filtered["rankingsList"])
