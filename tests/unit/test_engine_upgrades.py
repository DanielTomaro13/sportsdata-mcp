"""Tests for P0/P1 engine upgrades: CLI --groups, doctor safety/priority,
meta-tool search/suggestions, _build_body defaults, and prompt gating."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from click.testing import CliRunner

from sportsdata_mcp import cli, server
from sportsdata_mcp.config import Config
from sportsdata_mcp.doctor import _pick_endpoint_probe, _probe_endpoint
from sportsdata_mcp.http_client import HTTPClient
from sportsdata_mcp.prompts import register_prompts
from sportsdata_mcp.registry import _auth_line, _build_body
from sportsdata_mcp.spec import Endpoint, Example, Param, Provider
from sportsdata_mcp.spec_loader import load_all_specs


def test_serve_accepts_groups_flag_matching_manifest(tmp_path, monkeypatch):
    """manifest.json and smithery.yaml launch `serve --groups <selector>` — CLI must accept it."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    seen: dict = {}

    def fake_stdio(cfg):
        seen["groups"] = cfg.enabled_groups

    monkeypatch.setattr(server, "serve_stdio", fake_stdio)
    res = CliRunner().invoke(cli.cli, ["serve", "--groups", "free,sportsdatahq.*"])
    assert res.exit_code == 0, res.output
    assert seen["groups"] == ["free", "sportsdatahq.*"]


def test_doctor_never_probes_mutating_endpoints_and_prefers_cacheable_get():
    """Mutating POST/write endpoints are excluded; cacheable GETs beat ephemeral never_cache/POSTs."""
    write_ep = Endpoint(
        name="demo_write",
        group="demo.write",
        method="POST",
        summary="mutating",
        path="/write",
        examples=[Example(description="d", params={})],
    )
    assert _pick_endpoint_probe([write_ep]) == (None, None)

    post_pricer = Endpoint(
        name="demo_sgm_price",
        group="demo.sport",
        method="POST",
        read_only=True,
        summary="pricer",
        path="/price",
        examples=[Example(description="d", params={"id": 1})],
        params=[Param(name="id", **{"in": "body"}, type="integer", required=True)],
    )
    live_pricer = Endpoint(
        name="demo_live_price",
        group="demo.sport",
        method="GET",
        never_cache=True,
        summary="live pricer",
        path="/live/{id}",
        examples=[Example(description="d", params={"id": 1})],
        params=[Param(name="id", **{"in": "path"}, type="integer", required=True)],
    )
    stable_get = Endpoint(
        name="demo_ladder",
        group="demo.sport",
        method="GET",
        summary="stable reference",
        path="/ladder",
    )
    ep, args = _pick_endpoint_probe([post_pricer, live_pricer, stable_get])
    assert ep is stable_get
    assert args == {}


def test_build_body_applies_default_for_single_object_param():
    """Single `object` body param with default={} must emit {}, not None."""
    ep = Endpoint(
        name="demo_post",
        group="demo.promo",
        method="POST",
        read_only=True,
        summary="x",
        path="/promos",
        params=[Param(name="body", **{"in": "body"}, type="object", default={})],
    )
    assert _build_body(ep, {}) == {}


def test_auth_line_scopes_to_endpoint_auth_block():
    """SportsDataIO NFL tools should name SPORTSDATAIO_NFL_KEY, not all four sport keys."""
    specs = {s.provider.id: s for s in load_all_specs()}
    sdio = specs["sportsdataio"]
    nfl_ep = next(e for e in sdio.endpoints if e.name.startswith("sportsdataio_nfl_"))
    line = _auth_line(sdio.provider, nfl_ep.auth)
    assert "SPORTSDATAIO_NFL_KEY" in line
    assert "SPORTSDATAIO_NBA_KEY" not in line


async def test_search_tools_and_capability_suggestions():
    mcp, reg = server.build_server(Config(enabled_groups=["nhl.*", "mlb.*"]))
    try:
        raw = await mcp.call_tool("search_tools", {"query": "standings", "limit": 10})
        data = json.loads(raw.content[0].text)
        assert data["total_matches"] >= 2
        assert all("standings" in t["tool"] or "standings" in t["summary"].lower() for t in data["tools"])

        miss_raw = await mcp.call_tool("list_tools_by_capability", {"capability": "stats.lader"})
        miss = json.loads(miss_raw.content[0].text)
        assert miss["tools"] == []
        assert "stats.ladder" in miss["closest_capabilities"]

        groups_raw = await mcp.call_tool("list_available_groups", {})
        groups_data = json.loads(groups_raw.content[0].text)
        assert "presets" in groups_data and "free" in groups_data["presets"]
    finally:
        await reg.aclose()


def test_register_prompts_returns_exact_mcp_names_and_covers_entain_sleeper():
    class _FakeMCP:
        def __init__(self):
            self.names: list[str] = []

        def prompt(self, *, name: str, description: str):
            self.names.append(name)
            return lambda fn: fn

    fake = _FakeMCP()
    returned = register_prompts(fake, {"entain.rest", "sleeper.league"})
    assert returned == fake.names
    assert "racing-next-to-go" in returned
    assert "fantasy-waiver-wire" in returned


async def test_doctor_csv_accepts_octet_stream_and_rejects_html_or_binary():
    """GitHub Releases serves .csv as application/octet-stream; HTML/binary must still fail."""
    provider = Provider(id="demo", display_name="Demo", base_urls={"default": "https://example.test"})
    ep = Endpoint(
        name="demo_csv",
        group="demo.data",
        method="GET",
        summary="csv",
        path="/data.csv",
        response_format="csv",
    )

    async def _run_with(resp: httpx.Response) -> str:
        http = HTTPClient(provider, Config())
        http._client._transport = httpx.MockTransport(lambda _req: resp)
        try:
            return await _probe_endpoint(http, provider, ep, {}, lambda _line: None)
        finally:
            await http.aclose()

    csv_resp = httpx.Response(
        200,
        headers={"content-type": "application/octet-stream"},
        content=b"a,b\n1,2\n3,4\n",
    )
    assert await _run_with(csv_resp) == "ok"

    html_resp = httpx.Response(
        200,
        headers={"content-type": "application/octet-stream"},
        content=b"<!doctype html><html>blocked</html>\nline2\n",
    )
    assert await _run_with(html_resp) == "fail"

    bin_resp = httpx.Response(
        200,
        headers={"content-type": "application/octet-stream"},
        content=b"\x00\x01,header\n1,2\n",
    )
    assert await _run_with(bin_resp) == "fail"
