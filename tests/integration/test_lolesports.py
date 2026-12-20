"""LoL Esports (esports-api.lolesports.com) — registration (offline) + live probes.

Riot Games' official League of Legends Esports persisted gateway API. Ships the
public lolesports.com frontend API key as a literal default (overridable via
LOLESPORTS_API_KEY if Riot rotates it), so live tests work out of the box and
``xfail`` if the host is unreachable or the key has rotated.

Run the live tests with::

    pytest -m live tests/integration/test_lolesports.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import yaml
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.http_client import HTTPClient
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

LEC_LEAGUE_ID = "98767991302996019"
WORLDS_LEAGUE_ID = "98767975604431411"
SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/lolesports.yaml"


@pytest.fixture
async def lolesports_server():
    mcp, reg = build_server(Config(enabled_groups=["lolesports.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


def _spec_raw() -> dict:
    return yaml.safe_load(SPEC_PATH.read_text())


# ─── offline ────────────────────────────────────────────────────────────


async def test_lolesports_tools_registered(lolesports_server):
    names = {t.name for t in await lolesports_server.list_tools()}
    assert {
        "lolesports_leagues",
        "lolesports_tournaments",
        "lolesports_teams",
        "lolesports_schedule",
        "lolesports_live",
        "lolesports_standings",
    } <= names


def test_lolesports_provider_flags_and_defaults():
    """Provider is keyless (bundled public frontend key), shape-verified, and
    defaults locale `hl` to `en-US` on every endpoint."""
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "lolesports"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://esports-api.lolesports.com/persisted/gw"
    for ep in spec.endpoints:
        hl_params = [p for p in ep.params if p.name == "hl"]
        assert len(hl_params) == 1, f"{ep.name} missing `hl` locale param"
        assert hl_params[0].default == "en-US"


async def test_public_key_ships_as_default_and_env_overrides():
    """Works with LOLESPORTS_API_KEY unset via the bundled public lolesports.com key,
    and respects LOLESPORTS_API_KEY when set (key-rotation escape hatch)."""
    spec = load_spec(SPEC_PATH)
    saved = os.environ.pop("LOLESPORTS_API_KEY", None)
    try:
        http = HTTPClient(spec.provider, Config())
        header_name, value = await http.mint_auth("default")
        await http.aclose()
        assert header_name == "x-api-key"
        assert value == "0TvQnueqKa5mxJntVWt0w4LpLfEkrV1Ta8rQBb9Z"

        os.environ["LOLESPORTS_API_KEY"] = "rotated-test-key"
        http_override = HTTPClient(spec.provider, Config())
        header_name2, value2 = await http_override.mint_auth("default")
        await http_override.aclose()
        assert header_name2 == "x-api-key"
        assert value2 == "rotated-test-key"
    finally:
        if saved is None:
            os.environ.pop("LOLESPORTS_API_KEY", None)
        else:
            os.environ["LOLESPORTS_API_KEY"] = saved


def test_teams_endpoint_documents_large_payload_and_id_filter():
    """Unfiltered getTeams is ~1.5 MB; the spec must warn and expose the `id` slug filter."""
    raw = _spec_raw()
    teams_ep = next(ep for ep in raw["endpoints"] if ep["name"] == "lolesports_teams")
    assert "1.5 MB" in teams_ep["summary"]
    id_param = next((p for p in teams_ep["params"] if p["name"] == "id"), None)
    assert id_param is not None and not id_param.get("required", False)


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_leagues_and_tournaments_live(lolesports_server):
    """Leagues catalogue returns stable 18-digit leagueIds including LEC and Worlds,
    and getTournamentsForLeague wraps tournaments under data.leagues[0]."""
    try:
        lg_res = await lolesports_server.call_tool("lolesports_leagues", {"hl": "en-US"})
        t_res = await lolesports_server.call_tool(
            "lolesports_tournaments", {"leagueId": LEC_LEAGUE_ID, "hl": "en-US"}
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"LoL Esports API unavailable: {e}")

    leagues = _payload(lg_res)["data"]["leagues"]
    assert leagues
    ids = {lg["id"] for lg in leagues}
    assert {LEC_LEAGUE_ID, WORLDS_LEAGUE_ID} <= ids
    assert {"id", "slug", "name", "region"} <= set(leagues[0])

    tournaments = _payload(t_res)["data"]["leagues"][0]["tournaments"]
    assert tournaments
    assert {"id", "slug", "startDate", "endDate"} <= set(tournaments[0])


@pytest.mark.live
async def test_schedule_and_live_envelope_live(lolesports_server):
    """Schedule returns pages + events under data.schedule; live returns a list
    (empty between broadcasts is valid)."""
    try:
        sc_res = await lolesports_server.call_tool(
            "lolesports_schedule", {"leagueId": LEC_LEAGUE_ID, "hl": "en-US"}
        )
        lv_res = await lolesports_server.call_tool("lolesports_live", {"hl": "en-US"})
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"LoL Esports API unavailable: {e}")

    schedule = _payload(sc_res)["data"]["schedule"]
    assert "pages" in schedule and isinstance(schedule["events"], list)
    if schedule["events"]:
        assert {"startTime", "state", "league"} <= set(schedule["events"][0])

    live_events = _payload(lv_res)["data"]["schedule"]["events"]
    assert isinstance(live_events, list)


@pytest.mark.live
async def test_standings_live(lolesports_server):
    """Standings resolve for a LEC tournament and expose stages -> sections."""
    try:
        t_res = await lolesports_server.call_tool(
            "lolesports_tournaments", {"leagueId": LEC_LEAGUE_ID, "hl": "en-US"}
        )
        tournaments = _payload(t_res)["data"]["leagues"][0]["tournaments"]
        tid = tournaments[0]["id"]
        st_res = await lolesports_server.call_tool(
            "lolesports_standings", {"tournamentId": tid, "hl": "en-US"}
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"LoL Esports API unavailable: {e}")

    standings = _payload(st_res)["data"]["standings"]
    assert standings
    assert "stages" in standings[0]
    if standings[0]["stages"]:
        assert {"id", "name", "sections"} <= set(standings[0]["stages"][0])
