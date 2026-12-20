"""nfelo — registration & structural invariants (offline) + live CSV probes.

Open-source NFL Elo power ratings, current-week spread projections, and historical
game-level Elo + market spreads since 2009 (greerreNFL/nfelo on GitHub).

Run the live tests with::

    pytest -m live tests/integration/test_nfelo.py
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.http_client import HTTPClient
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

_SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/nfelo.yaml"
_EXPECTED_TOOLS = {
    "nfelo_elo_snapshot",
    "nfelo_predictions",
    "nfelo_games",
}


@pytest.fixture
async def nfelo_server():
    mcp, reg = build_server(Config(enabled_groups=["nfelo.*"]))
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


async def test_all_tools_registered(nfelo_server):
    names = {t.name for t in await nfelo_server.list_tools()}
    assert _EXPECTED_TOOLS <= names


def test_provider_flags_and_csv_invariants():
    spec = load_spec(_SPEC_PATH)
    assert spec.provider.id == "nfelo"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True
    assert {ep.name for ep in spec.endpoints} == _EXPECTED_TOOLS
    assert all(ep.response_format == "csv" for ep in spec.endpoints)
    # Fastest, smallest, always-populated endpoint must come first for `doctor`.
    assert spec.endpoints[0].name == "nfelo_elo_snapshot"
    # 404 file must stay excluded.
    assert not any("wt_ratings" in ep.path or "wt_ratings" in ep.name for ep in spec.endpoints)


async def test_pandas_unnamed_index_column_decodes_cleanly():
    """`elo_snapshot.csv` and `nfelo_games.csv` start with a leading comma from pandas'
    default index. Verify HTTPClient's CSV decoder parses all named columns intact."""
    spec = load_spec(_SPEC_PATH)
    sample = (
        ",season,week,team,nfelo_base,qb_adj,nfelo,pts_vs_avg\n"
        "0,2026,15,SF,1686.87,32.21,1719.08,8.89\n"
    )
    http = HTTPClient(spec.provider, Config(cache_ttl_override=0))
    http._client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, text=sample, headers={"content-type": "text/plain; charset=utf-8"})
        )
    )
    try:
        rows = await http.request_json(
            method="GET", base="default", url="/elo_snapshot.csv", response_format="csv"
        )
    finally:
        await http.aclose()
    assert len(rows) == 1
    assert rows[0][""] == "0"
    assert rows[0]["team"] == "SF"
    assert float(rows[0]["nfelo"]) == pytest.approx(1719.08)


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_elo_snapshot_live(nfelo_server):
    try:
        rows = _payload(await nfelo_server.call_tool("nfelo_elo_snapshot", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"nfelo unavailable: {e}")
    assert len(rows) == 32, "NFL has 32 teams"
    r = rows[0]
    assert {"season", "week", "team", "nfelo_base", "qb_adj", "nfelo", "pts_vs_avg"} <= set(r)
    assert float(r["nfelo"]) == pytest.approx(float(r["nfelo_base"]) + float(r["qb_adj"]), abs=1e-3)


@pytest.mark.live
async def test_predictions_live(nfelo_server):
    try:
        rows = _payload(await nfelo_server.call_tool("nfelo_predictions", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"nfelo predictions unavailable: {e}")
    assert rows, "prediction_tracker.csv should contain at least one game"
    r = rows[0]
    assert {
        "home_team",
        "away_team",
        "nfelo_projected_home_spread",
        "nfelo_projected_home_win_probability",
        "projected_winner",
        "projected_winner_probability",
    } <= set(r)
    assert "" not in r, "prediction_tracker.csv has no leading pandas index column"
    prob = float(r["nfelo_projected_home_win_probability"])
    assert 0.0 <= prob <= 1.0


@pytest.mark.live
async def test_games_history_live(nfelo_server):
    try:
        rows = _payload(await nfelo_server.call_tool("nfelo_games", {}))
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"nfelo games unavailable: {e}")
    assert len(rows) > 4000, "historical archive runs back to 2009"
    r = rows[0]
    assert {
        "game_id",
        "starting_nfelo_home",
        "starting_nfelo_away",
        "hfa_mod",
        "home_bye_mod",
        "nfelo_home_line_open",
        "nfelo_home_line_close",
        "nfelo_home_probability_close",
    } <= set(r)
    assert r["game_id"] == "2009_01_TEN_PIT"
