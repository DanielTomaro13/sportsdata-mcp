"""StatsBomb Open Data (raw.githubusercontent.com/hudl/open-data) — offline + live probes.

Hudl/StatsBomb's free, keyless public archive of event-level football data and
360 freeze-frame tracking JSON files on GitHub.

Offline tests pin the provider's keyless contract, static GitHub base URL, and
probe-ordering invariant (lightweight `statsbomb_competitions` and `statsbomb_lineups`
sit first in their groups so `doctor` never downloads multi-megabyte event or 360
files).

Run the live tests with::

    pytest -m live tests/integration/test_statsbomb.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/statsbomb.yaml"
_EXPECTED_TOOLS = {
    "statsbomb_competitions",
    "statsbomb_matches",
    "statsbomb_lineups",
    "statsbomb_events",
    "statsbomb_three_sixty",
}
# Frozen 2022 FIFA World Cup seeds (competition 43, season 106, Final match 3869685).
WORLD_CUP_COMPETITION_ID = 43
WORLD_CUP_2022_SEASON_ID = 106
WORLD_CUP_2022_FINAL_MATCH_ID = 3869685


@pytest.fixture
async def statsbomb_server():
    mcp, reg = build_server(Config(enabled_groups=["statsbomb.*"]))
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


async def test_tools_registered(statsbomb_server):
    names = {t.name for t in await statsbomb_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_spec_metadata_and_keyless_contract():
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "statsbomb"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://raw.githubusercontent.com/hudl/open-data/master/data"


def test_large_endpoints_are_documented_and_not_group_probes():
    """`events` (~3.7 MB) and `three-sixty` (~9.0 MB) must warn callers about size
    and must NOT be the first endpoint in their group (so doctor probes stay light)."""
    spec = load_spec(_SPEC_PATH)
    first_by_group: dict[str, str] = {}
    for ep in spec.endpoints:
        first_by_group.setdefault(ep.group, ep.name)
    assert first_by_group["statsbomb.reference"] == "statsbomb_competitions"
    assert first_by_group["statsbomb.match"] == "statsbomb_lineups"

    by_name = {ep.name: ep for ep in spec.endpoints}
    assert "LARGE" in by_name["statsbomb_events"].summary
    assert "LARGE" in by_name["statsbomb_three_sixty"].summary
    assert "404" in by_name["statsbomb_three_sixty"].summary


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_competitions_live(statsbomb_server):
    try:
        rows = _payload(await statsbomb_server.call_tool("statsbomb_competitions", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"StatsBomb Open Data unavailable: {e}")
    assert isinstance(rows, list) and len(rows) >= 50
    assert {
        "competition_id",
        "season_id",
        "country_name",
        "competition_name",
        "season_name",
        "match_available",
        "match_available_360",
    } <= set(rows[0])


@pytest.mark.live
async def test_matches_live(statsbomb_server):
    try:
        rows = _payload(
            await statsbomb_server.call_tool(
                "statsbomb_matches",
                {"competition_id": WORLD_CUP_COMPETITION_ID, "season_id": WORLD_CUP_2022_SEASON_ID},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"StatsBomb Open Data unavailable: {e}")
    assert isinstance(rows, list) and len(rows) == 64, "2022 FIFA World Cup had 64 matches"
    assert {
        "match_id",
        "match_date",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "competition_stage",
    } <= set(rows[0])


@pytest.mark.live
async def test_lineups_live(statsbomb_server):
    try:
        rows = _payload(
            await statsbomb_server.call_tool(
                "statsbomb_lineups",
                {"match_id": WORLD_CUP_2022_FINAL_MATCH_ID},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"StatsBomb Open Data unavailable: {e}")
    assert isinstance(rows, list) and len(rows) == 2
    assert {"team_id", "team_name", "lineup"} <= set(rows[0])
    assert {"player_id", "player_name", "jersey_number", "positions"} <= set(rows[0]["lineup"][0])
