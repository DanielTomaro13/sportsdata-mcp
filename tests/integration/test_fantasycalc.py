"""FantasyCalc (api.fantasycalc.com) — registration (offline) + live probes.

Crowdsourced NFL dynasty and redraft trade values derived from real completed
trades, with Sleeper/MFL/ESPN cross-platform player IDs — free and keyless.

Run the live tests with::

    pytest -m live tests/integration/test_fantasycalc.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import pytest_asyncio
from fastmcp.exceptions import ToolError as MCPToolError

from sportsdata_mcp.config import Config
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_spec

SPEC_PATH = Path(__file__).resolve().parents[2] / "src/sportsdata_mcp/specs/fantasycalc.yaml"


@pytest_asyncio.fixture(loop_scope="function")
async def fantasycalc_server():
    mcp, reg = build_server(Config(enabled_groups=["fantasycalc.*"]))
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


async def test_tools_registered(fantasycalc_server):
    names = {t.name for t in await fantasycalc_server.list_tools()}
    assert "fantasycalc_values" in names


def test_spec_metadata_and_invariants():
    spec = load_spec(SPEC_PATH)
    assert spec.provider.id == "fantasycalc"
    assert spec.provider.requires_user_key is False
    assert spec.provider.shapes_verified is True

    ep = spec.endpoints[0]
    assert ep.name == "fantasycalc_values"
    assert ep.path == "/values/current"
    assert ep.examples

    params = {p.name: p for p in ep.params}
    # isDynasty and numQbs are required upstream (404 if absent), so both carry defaults.
    assert params["isDynasty"].default is True
    assert params["numQbs"].default == 1
    assert params["numQbs"].enum == [1, 2]
    assert params["numTeams"].default == 12
    assert params["ppr"].enum == [0, 0.5, 1]
    # tep=te+++ returns HTTP 404 upstream and must not be advertised.
    assert params["tep"].enum == ["none", "te+", "te++"]
    assert params["tep"].default is None


# ─── live ───────────────────────────────────────────────────────────────


@pytest.mark.live
async def test_dynasty_values_and_cross_platform_ids_live(fantasycalc_server):
    try:
        rows = _payload(
            await fantasycalc_server.call_tool(
                "fantasycalc_values",
                {"isDynasty": True, "numQbs": 1, "numTeams": 12, "ppr": 1},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"fantasycalc unavailable: {e}")
    assert isinstance(rows, list)
    assert len(rows) >= 250, "dynasty universe should include ~400 players + rookie picks"
    top = rows[0]
    assert {
        "player", "value", "overallRank", "positionRank", "trend30Day", "redraftValue", "combinedValue"
    } <= set(top)
    assert top["overallRank"] == 1
    player = top["player"]
    assert {"id", "name", "sleeperId", "mflId", "position"} <= set(player)
    assert player["sleeperId"] and player["mflId"]


@pytest.mark.live
async def test_redraft_and_superflex_te_premium_live(fantasycalc_server):
    try:
        redraft = _payload(
            await fantasycalc_server.call_tool(
                "fantasycalc_values",
                {"isDynasty": False, "numQbs": 1, "numTeams": 12, "ppr": 0.5},
            )
        )
        sf_tep = _payload(
            await fantasycalc_server.call_tool(
                "fantasycalc_values",
                {"isDynasty": True, "numQbs": 2, "numTeams": 12, "ppr": 1, "tep": "te+"},
            )
        )
    except (MCPToolError, RuntimeError) as e:
        pytest.xfail(f"fantasycalc unavailable: {e}")
    assert isinstance(redraft, list) and len(redraft) >= 100
    assert isinstance(sf_tep, list) and len(sf_tep) > len(redraft)
    # Superflex lifts top QB value substantially relative to 1QB.
    sf_qb1 = next(r for r in sf_tep if r["player"]["position"] == "QB")
    assert sf_qb1["value"] > 5000
