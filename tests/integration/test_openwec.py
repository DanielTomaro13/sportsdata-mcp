"""OpenWEC (api.openwec.com) — registration (offline) + live probes.

Endurance motorsport timing, classification, stint analytics, lap gaps,
race-control neutralisations and driver search across WEC, IMSA, ELMS, ALMS
and Michelin Le Mans Cup. Fully keyless on all nine modelled endpoints.

Run the live tests with::

    pytest -m live tests/integration/test_openwec.py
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

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/openwec.yaml"
SERIES_KEY = "WEC"
SEASON_YEAR = 2025


@pytest.fixture
async def openwec_server():
    mcp, reg = build_server(Config(enabled_groups=["openwec.*"]))
    try:
        yield mcp
    finally:
        await reg.aclose()


def _payload(result):
    if result.structured_content is not None:
        d = result.structured_content
        return d["result"] if set(d) == {"result"} else d
    return json.loads(result.content[0].text) if result.content else []


def _spec_raw() -> dict:
    return yaml.safe_load(SPEC_PATH.read_text())


# ─── offline ────────────────────────────────────────────────────────────


async def test_openwec_tools_registered(openwec_server):
    names = {t.name for t in await openwec_server.list_tools()}
    assert {
        "openwec_series",
        "openwec_seasons",
        "openwec_events",
        "openwec_sessions",
        "openwec_session_results",
        "openwec_session_stints",
        "openwec_session_gaps",
        "openwec_session_race_control",
        "openwec_drivers_search",
    } <= names


def test_openwec_provider_flags_and_broken_endpoints_excluded():
    """Provider is keyless and shape-verified; /pace (401) and /season/stats (timeout)
    must remain excluded."""
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "openwec"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert spec.provider.base_urls["default"] == "https://api.openwec.com/api/v1"
    paths = [ep.path for ep in spec.endpoints]
    assert not any(p.endswith("/pace") for p in paths), "/pace returned 401 and must not be exposed"
    assert not any("season/stats" in p for p in paths), "/season/stats timed out and must not be exposed"


def test_sessions_endpoint_uses_full_hierarchical_path():
    """The flat `/events/{event_id}/sessions` path returns 404; sessions MUST sit under
    `/series/{series_key}/seasons/{year}/events/{event_id}/sessions`."""
    raw = _spec_raw()
    ep = next(e for e in raw["endpoints"] if e["name"] == "openwec_sessions")
    assert ep["path"] == "/series/{series_key}/seasons/{year}/events/{event_id}/sessions"
    path_params = {p["name"] for p in ep["params"] if p["in"] == "path" and p.get("required")}
    assert path_params == {"series_key", "year", "event_id"}


def test_drivers_search_uses_required_name_query_param():
    """Passing `?q=` returns HTTP 422; OpenWEC requires `?name=`."""
    raw = _spec_raw()
    ep = next(e for e in raw["endpoints"] if e["name"] == "openwec_drivers_search")
    names = {p["name"]: p for p in ep["params"]}
    assert "name" in names and names["name"]["in"] == "query" and names["name"]["required"] is True
    assert "q" not in names


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_series_seasons_events_chain_live(openwec_server):
    """Top-level navigation chain: series -> WEC seasons -> 2025 WEC events."""
    try:
        series = _payload(await openwec_server.call_tool("openwec_series", {}))
        seasons = _payload(await openwec_server.call_tool("openwec_seasons", {"series_key": SERIES_KEY}))
        events = _payload(
            await openwec_server.call_tool("openwec_events", {"series_key": SERIES_KEY, "year": SEASON_YEAR})
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"OpenWEC API unavailable: {e}")

    assert isinstance(series, list) and series
    assert {"id", "key", "name"} <= set(series[0])
    assert {"WEC", "IMSA"} <= {s["key"] for s in series}

    assert isinstance(seasons, list) and seasons
    assert {"id", "raw_id", "year", "label"} <= set(seasons[0])

    assert isinstance(events, list) and events
    assert {"id", "raw_id", "name", "round"} <= set(events[0])


@pytest.mark.live
async def test_sessions_results_stints_and_race_control_live(openwec_server):
    """Walk from 2025 WEC Round 1 into its race session and verify results, stints
    and race-control shapes."""
    try:
        events = _payload(
            await openwec_server.call_tool("openwec_events", {"series_key": SERIES_KEY, "year": SEASON_YEAR})
        )
        event_id = events[0]["id"]
        sessions = _payload(
            await openwec_server.call_tool(
                "openwec_sessions",
                {"series_key": SERIES_KEY, "year": SEASON_YEAR, "event_id": event_id},
            )
        )
        race = next(
            (s for s in sessions if "race" in str(s.get("session_type", "")).lower() or "race" in str(s.get("name", "")).lower()),
            sessions[-1],
        )
        session_id = race["id"]
        results = _payload(await openwec_server.call_tool("openwec_session_results", {"session_id": session_id}))
        stints = _payload(await openwec_server.call_tool("openwec_session_stints", {"session_id": session_id}))
        rc = _payload(await openwec_server.call_tool("openwec_session_race_control", {"session_id": session_id}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"OpenWEC API unavailable: {e}")

    assert isinstance(sessions, list) and sessions
    assert {"id", "name", "session_type"} <= set(sessions[0])

    assert isinstance(results, list) and results
    assert {"position", "car_number", "car_class", "team", "laps"} <= set(results[0])

    assert isinstance(stints, list)
    if stints:
        assert {"car_number", "stint_number", "start_lap", "end_lap"} <= set(stints[0])

    assert isinstance(rc, list)
    if rc:
        assert {"flag", "start_lap", "end_lap"} <= set(rc[0])


@pytest.mark.live
async def test_drivers_search_live(openwec_server):
    """Driver search with `?name=Conway` returns matching driver metadata."""
    try:
        drivers = _payload(await openwec_server.call_tool("openwec_drivers_search", {"name": "Conway"}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"OpenWEC API unavailable: {e}")

    assert isinstance(drivers, list) and drivers
    assert {"id", "first_name", "last_name", "country", "imsa_driver_rating"} <= set(drivers[0])
