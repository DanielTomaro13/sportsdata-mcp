"""Real-money placement must not run until the user approves it.

Annotations alone are not enough: a client that auto-approves tools would still
place a bet. The server-side gate is on by default and can be turned off only
with an explicit opt-out.
"""

from __future__ import annotations

import httpx
import pytest

from sportsdata_mcp.bet_approval import (
    BetApprovalGate,
    args_fingerprint,
    is_bet_write_tool,
    require_bet_approval,
)
from sportsdata_mcp.config import Config, load_config
from sportsdata_mcp.errors import ToolError
from sportsdata_mcp.http_client import HTTPClient
from sportsdata_mcp.registry import make_endpoint_handler
from sportsdata_mcp.server import build_server
from sportsdata_mcp.spec_loader import load_all_specs


def test_approval_defaults_on(monkeypatch):
    monkeypatch.delenv("SPORTSDATA_REQUIRE_BET_APPROVAL", raising=False)
    assert require_bet_approval() is True
    assert require_bet_approval(config_value=None) is True


def test_explicit_opt_out(monkeypatch):
    monkeypatch.setenv("SPORTSDATA_REQUIRE_BET_APPROVAL", "false")
    assert require_bet_approval() is False
    monkeypatch.setenv("SPORTSDATA_REQUIRE_BET_APPROVAL", "true")
    assert require_bet_approval(config_value=False) is True


def test_unrecognised_env_does_not_disable_the_gate(monkeypatch):
    monkeypatch.setenv("SPORTSDATA_REQUIRE_BET_APPROVAL", "maybe")
    assert require_bet_approval() is True
    # Fail closed even when the config file tried to opt out.
    assert require_bet_approval(config_value=False) is True


def test_config_file_can_opt_out_when_env_is_unset(tmp_path, monkeypatch):
    monkeypatch.delenv("SPORTSDATA_REQUIRE_BET_APPROVAL", raising=False)
    monkeypatch.delenv("SPORTSDATA_MCP_CONFIG", raising=False)
    monkeypatch.delenv("SPORTSDATA_MCP_GROUPS", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sportsdata-mcp.yaml").write_text("require_bet_approval: false\n")
    cfg = load_config()
    assert cfg.require_bet_approval is False
    assert require_bet_approval(config_value=cfg.require_bet_approval) is False


def test_env_beats_config_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SPORTSDATA_REQUIRE_BET_APPROVAL", "true")
    monkeypatch.delenv("SPORTSDATA_MCP_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sportsdata-mcp.yaml").write_text("require_bet_approval: false\n")
    cfg = load_config()
    assert cfg.require_bet_approval is True


def test_yahoo_writes_are_not_bet_writes():
    assert is_bet_write_tool("yahoo_save_lineup", "yahoo.write") is False
    assert is_bet_write_tool("sportsbet_place_bet", "sportsbet.write") is True
    assert is_bet_write_tool("tab_place_bet", "tab.write") is True


def test_token_is_bound_to_arguments_and_single_use():
    gate = BetApprovalGate(required=True)
    args = {"stake": 1, "confirmation_token": None}
    token = gate.issue("tab_place_bet", args)
    gate.consume("tab_place_bet", {"stake": 1}, token)
    with pytest.raises(ToolError) as reused:
        gate.consume("tab_place_bet", {"stake": 1}, token)
    assert reused.value.code == "BET_APPROVAL_REQUIRED"

    token = gate.issue("tab_place_bet", {"stake": 1})
    with pytest.raises(ToolError) as mismatch:
        gate.consume("tab_place_bet", {"stake": 2}, token)
    assert mismatch.value.code == "BET_APPROVAL_MISMATCH"
    assert args_fingerprint("tab_place_bet", {"stake": 1}) != args_fingerprint("tab_place_bet", {"stake": 2})


def _place_endpoint():
    spec = next(s for s in load_all_specs() if s.provider.id == "tab")
    return spec, next(e for e in spec.endpoints if e.name == "tab_place_bet")


@pytest.mark.anyio
async def test_default_gate_blocks_placement_without_approval(monkeypatch):
    monkeypatch.delenv("SPORTSDATA_REQUIRE_BET_APPROVAL", raising=False)
    spec, ep = _place_endpoint()
    sent = []

    def handler(request):
        sent.append(str(request.url))
        return httpx.Response(201, json={"ok": True})

    http = HTTPClient(spec.provider, Config())
    http._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gate = BetApprovalGate(required=True)
    tool = make_endpoint_handler(ep, http, gate)
    try:
        result = await tool(
            accountNumber=1,
            transactionId="abc",
            decoTokens=["t"],
            bets=[{"stake": "1.00"}],
        )
    finally:
        await http.aclose()
    assert sent == []
    assert result["status"] == "approval_required"
    assert result["placed"] is False
    assert result["confirmation_token"]


@pytest.mark.anyio
async def test_confirmation_token_allows_the_mocked_placement(monkeypatch):
    monkeypatch.delenv("SPORTSDATA_REQUIRE_BET_APPROVAL", raising=False)
    spec, ep = _place_endpoint()
    sent = []

    def handler(request):
        sent.append(request.method)
        return httpx.Response(201, json={"bets": [{"status": "ok"}]})

    http = HTTPClient(spec.provider, Config())
    http._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gate = BetApprovalGate(required=True)
    tool = make_endpoint_handler(ep, http, gate)
    args = {"accountNumber": 1, "transactionId": "abc", "decoTokens": ["t"], "bets": [{"stake": "1.00"}]}
    try:
        challenge = await tool(**args)
        placed = await tool(**args, confirmation_token=challenge["confirmation_token"])
    finally:
        await http.aclose()
    assert sent == ["POST"]
    assert placed["bets"][0]["status"] == "ok"


@pytest.mark.anyio
async def test_opt_out_places_without_a_token(monkeypatch):
    monkeypatch.setenv("SPORTSDATA_REQUIRE_BET_APPROVAL", "false")
    spec, ep = _place_endpoint()
    sent = []

    def handler(request):
        sent.append(request.method)
        return httpx.Response(201, json={"bets": [{"status": "ok"}]})

    http = HTTPClient(spec.provider, Config())
    http._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gate = BetApprovalGate(required=require_bet_approval())
    tool = make_endpoint_handler(ep, http, gate)
    try:
        placed = await tool(
            accountNumber=1,
            transactionId="abc",
            decoTokens=["t"],
            bets=[{"stake": "1.00"}],
        )
    finally:
        await http.aclose()
    assert gate.required is False
    assert sent == ["POST"]
    assert placed["bets"][0]["status"] == "ok"


@pytest.mark.anyio
async def test_registered_place_tool_exposes_confirmation_token(monkeypatch):
    monkeypatch.delenv("SPORTSDATA_REQUIRE_BET_APPROVAL", raising=False)
    mcp, reg = build_server(Config(enabled_groups=["tab.write"]))
    try:
        tools = {t.name: t for t in await mcp.list_tools()}
        place = tools["tab_place_bet"]
        assert place.annotations.readOnlyHint is False
        assert place.annotations.destructiveHint is True
        props = (place.parameters or {}).get("properties", {})
        assert "confirmation_token" in props
        result = await mcp.call_tool(
            "tab_place_bet",
            {
                "accountNumber": 1,
                "transactionId": "abc",
                "decoTokens": ["t"],
                "bets": [{"stake": "1.00"}],
            },
        )
        payload = result.data if hasattr(result, "data") else result
        if isinstance(payload, list):
            payload = payload[0]
        text = str(payload)
        assert "approval_required" in text
    finally:
        await reg.aclose()


def test_dabble_dry_run_cannot_be_flipped_into_a_placement():
    """dabble_validate_bet shares POST /bets with placement and sits in dabble.sport,
    which presets enable. validateOnly false would stake money without the write gate."""
    from sportsdata_mcp.errors import ToolError
    from sportsdata_mcp.registry import _build_body
    from sportsdata_mcp.spec_loader import load_all_specs

    spec = next(s for s in load_all_specs() if s.provider.id == "dabble")
    validate = next(e for e in spec.endpoints if e.name == "dabble_validate_bet")
    place = next(e for e in spec.endpoints if e.name == "dabble_place_bet")
    assert _build_body(validate, {"bets": [{"amount": 50}]})["validateOnly"] is True
    assert _build_body(place, {"bets": [{"amount": 50}]})["validateOnly"] is False
    try:
        _build_body(validate, {"bets": [{"amount": 50}], "validateOnly": False})
    except ToolError as exc:
        assert exc.code == "INVALID_ENUM"
    else:
        raise AssertionError("validateOnly false must be rejected on the dry-run tool")


@pytest.mark.anyio
async def test_approval_status_meta_tool_reports_default_on(monkeypatch):
    monkeypatch.delenv("SPORTSDATA_REQUIRE_BET_APPROVAL", raising=False)
    mcp, reg = build_server(Config(enabled_groups=[]))
    try:
        result = await mcp.call_tool("sportsdata_bet_approval_status", {})
        payload = result.data if hasattr(result, "data") else result
        if not isinstance(payload, dict):
            payload = result.structured_content
        assert payload["require_bet_approval"] is True
        assert payload["env"] == "SPORTSDATA_REQUIRE_BET_APPROVAL"
    finally:
        await reg.aclose()
