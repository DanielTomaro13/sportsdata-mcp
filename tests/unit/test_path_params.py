"""Path-parameter validation, encoding, and enum enforcement."""

from __future__ import annotations

import httpx
import pytest

from sportsdata_mcp.config import Config
from sportsdata_mcp.dispatchers.templated_rest import make_templated_rest_dispatcher
from sportsdata_mcp.errors import ToolError
from sportsdata_mcp.http_client import HTTPClient
from sportsdata_mcp.path_params import encode_path_value, interpolate_path_template
from sportsdata_mcp.registry import _build_query, _interpolate_path
from sportsdata_mcp.spec import (
    AuthNone,
    Dispatcher,
    Endpoint,
    Param,
    Provider,
    Spec,
    TemplatedOperation,
)


def _ep(params: list[dict], *, path: str) -> Endpoint:
    return Endpoint(
        name="t_tool",
        group="t.public.core",
        summary="s",
        path=path,
        params=[Param.model_validate(p) for p in params],
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("CD_M1", "CD_M1"),
        ("4306981996,4309057043", "4306981996,4309057043"),
        ("nfl,nba", "nfl,nba"),
        ("449.p.31883", "449.p.31883"),
        ("eng.1", "eng.1"),
        ("serie-a::Football_Season::5f0e080fc3a44073984b75b3a8e06a8a",
         "serie-a::Football_Season::5f0e080fc3a44073984b75b3a8e06a8a"),
        ("AFL Football", "AFL%20Football"),
        ("AFL%20Football", "AFL%20Football"),
        ("Queen Anne Stakes (All In)", "Queen%20Anne%20Stakes%20(All%20In)"),
        ("2026-06-03-am", "2026-06-03-am"),
        (123, "123"),
    ],
)
def test_legitimate_path_values_are_preserved_or_encoded(value, expected):
    assert encode_path_value("id", value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "../admin",
        "..",
        ".",
        "foo/bar",
        "foo\\bar",
        "foo?x=1",
        "foo#frag",
        "foo%2Fbar",
        "foo%2fbar",
        "%2e%2e",
        "%2e%2e/admin",
        "..%2fadmin",
        "%252e%252e",
        "foo%252fbar",
        "foo\nbar",
        "foo\x00bar",
        "",
    ],
)
def test_unsafe_path_values_are_rejected(value):
    with pytest.raises(ToolError) as ei:
        encode_path_value("id", value)
    assert ei.value.code == "INVALID_PATH_PARAM"
    assert ei.value.recoverable is True


def test_interpolate_path_encodes_and_keeps_suffix():
    ep = _ep(
        [{"name": "eventId", "in": "path", "type": "integer"},
         {"name": "outcomeIds", "in": "path", "type": "string"}],
        path="/onDemandPricing/event/{eventId}/outcome/{outcomeIds}.json",
    )
    assert (
        _interpolate_path(ep, {"eventId": 1028856020, "outcomeIds": "4306981996,4309057043"})
        == "/onDemandPricing/event/1028856020/outcome/4306981996,4309057043.json"
    )


def test_interpolate_path_encodes_spaces_without_double_encoding():
    ep = _ep(
        [{"name": "sport", "in": "path", "type": "string"}],
        path="/tab-info-service/sports/{sport}",
    )
    assert _interpolate_path(ep, {"sport": "AFL Football"}) == "/tab-info-service/sports/AFL%20Football"
    assert _interpolate_path(ep, {"sport": "AFL%20Football"}) == "/tab-info-service/sports/AFL%20Football"


def test_interpolate_path_rejects_segment_escape():
    ep = _ep([{"name": "matchId", "in": "path", "type": "string"}], path="/v2/matches/{matchId}")
    with pytest.raises(ToolError) as ei:
        _interpolate_path(ep, {"matchId": "../admin"})
    assert ei.value.code == "INVALID_PATH_PARAM"


def test_interpolate_path_does_not_expand_placeholders_inside_values():
    ep = _ep(
        [{"name": "a", "in": "path", "type": "string"},
         {"name": "b", "in": "path", "type": "string"}],
        path="/{a}/{b}",
    )
    # `{` and `}` are encoded, so a value cannot rewrite a later placeholder.
    assert _interpolate_path(ep, {"a": "{b}", "b": "ok"}) == "/%7Bb%7D/ok"


def test_path_enum_is_enforced_at_interpolation():
    ep = _ep(
        [{"name": "league", "in": "path", "type": "string", "enum": ["nfl", "nba"]}],
        path="/scoreboard/{league}",
    )
    assert _interpolate_path(ep, {"league": "nfl"}) == "/scoreboard/nfl"
    with pytest.raises(ToolError) as ei:
        _interpolate_path(ep, {"league": "mlb"})
    assert ei.value.code == "INVALID_ENUM"
    assert ei.value.recoverable is True


def test_integer_path_enum_accepts_numeric_and_string_forms():
    ep = _ep(
        [{"name": "series", "in": "path", "type": "integer", "enum": [1, 2, 3]}],
        path="/series/{series}",
    )
    assert _interpolate_path(ep, {"series": 1}) == "/series/1"
    assert _interpolate_path(ep, {"series": "2"}) == "/series/2"
    with pytest.raises(ToolError) as ei:
        _interpolate_path(ep, {"series": 9})
    assert ei.value.code == "INVALID_ENUM"


def test_query_enum_is_enforced():
    ep = _ep(
        [{"name": "sort", "in": "query", "type": "string", "enum": ["asc", "desc"]}],
        path="/v2/x",
    )
    assert _build_query(ep, {"sort": "asc"}) == {"sort": "asc"}
    with pytest.raises(ToolError) as ei:
        _build_query(ep, {"sort": "sideways"})
    assert ei.value.code == "INVALID_ENUM"


class _RecordingHTTP:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def request_json(self, **kwargs):
        self.calls.append(kwargs)
        return {"ok": True}


def _dispatcher() -> Dispatcher:
    return Dispatcher(
        name="afl_cfs_call",
        group="afl.premium.cfs",
        kind="templated_rest",
        summary="CFS dispatcher",
        base="premium",
        auth="premium",
        catalog_resource="afl://cfs/operations",
        operations=[
            TemplatedOperation(
                name="matchItem",
                path="/cfs/afl/matchItem/{matchProviderId}",
                path_params=["matchProviderId"],
            ),
        ],
    )


def _spec() -> Spec:
    return Spec(
        provider=Provider(
            id="afl",
            display_name="AFL",
            base_urls={"premium": "https://api.afl.com.au"},
        )
    )


async def test_templated_rest_encodes_path_params():
    http = _RecordingHTTP()
    handler = make_templated_rest_dispatcher(_dispatcher(), _spec(), http)
    await handler(operation="matchItem", path_params={"matchProviderId": "CD M1"})
    assert http.calls[0]["url"] == "/cfs/afl/matchItem/CD%20M1"


async def test_templated_rest_rejects_unsafe_path_params():
    http = _RecordingHTTP()
    handler = make_templated_rest_dispatcher(_dispatcher(), _spec(), http)
    with pytest.raises(ToolError) as ei:
        await handler(operation="matchItem", path_params={"matchProviderId": "../secret"})
    assert ei.value.code == "INVALID_PATH_PARAM"
    assert not http.calls


def _http_client() -> tuple[HTTPClient, list[str]]:
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, json={"ok": True}, headers={"content-type": "application/json"})

    provider = Provider(
        id="demo",
        display_name="Demo",
        base_urls={"default": "https://api.demo.test/v1"},
        auth={"default": AuthNone()},
    )
    http = HTTPClient(provider, Config(cache_ttl_override=0))
    http._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)
    return http, seen


async def test_http_client_sends_encoded_legitimate_path():
    http, seen = _http_client()
    try:
        await http.request(method="GET", base="default", url="/sports/AFL%20Football")
    finally:
        await http.aclose()
    assert seen == ["https://api.demo.test/v1/sports/AFL%20Football"]


@pytest.mark.parametrize(
    "url",
    [
        "/matches/../admin",
        "/matches/foo/../../admin",
        "/matches/%2e%2e/admin",
        "/matches/foo?x=1",
        "/matches/foo#frag",
        "matches/1",
        "/matches/foo\\bar",
    ],
)
async def test_http_client_rejects_unsafe_request_paths(url):
    http, seen = _http_client()
    try:
        with pytest.raises(ToolError) as ei:
            await http.request(method="GET", base="default", url=url)
        assert ei.value.code == "INVALID_PATH_PARAM"
        assert seen == []
    finally:
        await http.aclose()


def test_interpolate_path_template_requires_placeholders():
    with pytest.raises(ToolError) as ei:
        interpolate_path_template("/x/{id}", {})
    assert ei.value.code == "MISSING_PATH_PARAM"
