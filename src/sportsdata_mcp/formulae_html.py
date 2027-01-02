"""Parse the public fiaformulae.com HTML that replaced the retired Pulselive API.

`api.formula-e.pulselive.com` stopped completing TLS (observed 2027-01-02: the
TCP connection opens and the handshake is dropped with zero bytes). The official
site now server-renders seasons, calendars and standings. These helpers turn
those pages back into the JSON shapes the Formula E tools already returned, so
callers keep the same tool names.

Season ids are the site's numeric season numbers (`12` = S12 / 2026), not the
old championship uuids. A race id is `{season}/{round-slug}`, taken from the
calendar links (`12/17-london`).
"""

from __future__ import annotations

import html as html_lib
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from .errors import ToolError

_SEASON = re.compile(
    r'\\?"id\\?":\\?"(\d+)\\?",\\?"text\\?":\\?"([^"\\]+)\\?",\\?"href\\?":\\?"[^"\\]*results-and-standings'
)
_DRIVER_ROW = re.compile(r'data-testid="standings-row-driver">(.*?)</tr>', re.DOTALL)
_TEAM_ROW = re.compile(r'data-testid="standings-row-team">(.*?)</tr>', re.DOTALL)
_RESULT_ROW = re.compile(r'data-testid="results-row-result">(.*?)</tr>', re.DOTALL)
_ROUND_HREF = re.compile(
    r'results-and-standings\?season=(\d+)(?:&amp;|&)round=([a-z0-9-]+)',
    re.IGNORECASE,
)
_SPORTS_EVENT = re.compile(
    r'"@type"\s*:\s*"SportsEvent"\s*,\s*"name"\s*:\s*"([^"]+)"\s*,\s*"sport"\s*:\s*"[^"]*"\s*,\s*"startDate"\s*:\s*"([^"]+)"'
    r'.*?"addressLocality"\s*:\s*"([^"]*)"\s*,\s*"addressCountry"\s*:\s*"([^"]*)"',
    re.DOTALL,
)
_TAG = re.compile(r"<[^>]+>")
_POINTS = re.compile(r'standingsRow__points__[^"]*">\s*([^<]+)\s*<')
_ROUND_POINTS = re.compile(r'standingsRow__roundPoints__[^"]*">\s*([^<]+)\s*<')
_POSITION = re.compile(r"standingsRow__position__[^>]*>\s*(\d+)\s*<")
_RESULT_POS = re.compile(r"resultsRow__positionInner__[^>]*>\s*(\d+)")


def rewrite_formulae_request(url: str, params: dict | None) -> tuple[str, dict | None]:
    """Turn a race id (`12/17-london`) into the site's season + round query."""
    if not params or "raceId" not in params:
        return url, params
    race_id = str(params["raceId"])
    season, sep, rnd = race_id.partition("/")
    if not sep or not season.isdigit() or not rnd:
        raise ToolError(
            "raceId must be '{season}/{round-slug}' from formulae_races, e.g. '12/17-london'",
            recoverable=True,
            code="INVALID_ARGUMENT",
        )
    rewritten = {k: v for k, v in params.items() if k != "raceId"}
    rewritten["season"] = season
    rewritten["round"] = rnd
    return url, rewritten


def decode_formulae_html(page: str, url: str, kind: str) -> dict | list:
    """Decode one Formula E HTML page into the tool's documented JSON shape."""
    query = parse_qs(urlparse(url).query)
    if kind == "formulae_championships":
        return _championships(page)
    if kind == "formulae_races":
        return _races(page, query)
    if kind == "formulae_race":
        return _race(page, query)
    if kind == "formulae_driver_standings":
        return _drivers(page)
    if kind == "formulae_team_standings":
        return _teams(page)
    raise ToolError(f"no Formula E HTML decoder for {kind}", recoverable=False, code="DECODE_ERROR")


def _text(fragment: str) -> str:
    return html_lib.unescape(_TAG.sub(" ", fragment))


def _championships(page: str) -> dict:
    found: dict[str, str] = {}
    for season_id, label in _SEASON.findall(page):
        found[season_id] = html_lib.unescape(label)
    if not found:
        raise ToolError(
            "Formula E season list was not in the standings page",
            recoverable=True,
            code="DECODE_ERROR",
        )
    latest = max(found, key=lambda s: int(s))
    current_has_rows = bool(_DRIVER_ROW.search(page) or _TEAM_ROW.search(page))
    championships = []
    for season_id in sorted(found, key=lambda s: int(s)):
        if season_id != latest:
            status = "Past"
        elif current_has_rows:
            status = "Live"
        else:
            status = "Future"
        championships.append({"id": season_id, "name": found[season_id], "status": status})
    return {"championships": championships}


def _races(page: str, query: dict[str, list[str]]) -> dict:
    season = (query.get("season") or [""])[0]
    rounds: list[tuple[str, str]] = []
    seen: set[str] = set()
    for season_id, slug in _ROUND_HREF.findall(page):
        if season and season_id != season:
            continue
        if slug in seen:
            continue
        seen.add(slug)
        rounds.append((season_id, slug))
    events = _SPORTS_EVENT.findall(page)
    races = []
    for index, (season_id, slug) in enumerate(rounds):
        name, date, city, country = ("", "", "", "")
        if index < len(events):
            name, date, city, country = events[index]
        sequence = _round_sequence(slug, index)
        races.append(
            {
                "id": f"{season_id}/{slug}",
                "name": html_lib.unescape(name) or slug,
                "sequence": sequence,
                "date": date,
                "city": html_lib.unescape(city),
                "country": country,
                "championship": season_id,
            }
        )
    if not races:
        raise ToolError(
            "Formula E calendar page contained no rounds",
            recoverable=True,
            code="DECODE_ERROR",
        )
    return {"pageInfo": {"season": season or (rounds[0][0] if rounds else ""), "count": len(races)}, "races": races}


def _round_sequence(slug: str, index: int) -> int:
    head = slug.split("-", 1)[0]
    return int(head) if head.isdigit() else index + 1


def _race(page: str, query: dict[str, list[str]]) -> dict:
    season = (query.get("season") or [""])[0]
    rnd = (query.get("round") or [""])[0]
    rows = []
    for fragment in _RESULT_ROW.findall(page):
        pos = _RESULT_POS.search(fragment)
        name = _driver_name(fragment)
        if not name:
            continue
        rows.append({"position": int(pos.group(1)) if pos else None, "driverName": name})
    title = re.search(r"<title>(.*?)</title>", page, re.DOTALL)
    return {
        "id": f"{season}/{rnd}" if season and rnd else rnd,
        "name": html_lib.unescape(_text(title.group(1))).strip() if title else rnd,
        "championship": season,
        "round": rnd,
        "hasRaceResults": bool(rows),
        "classification": rows,
    }


def _drivers(page: str) -> list[dict[str, Any]]:
    rows = []
    for fragment in _DRIVER_ROW.findall(page):
        name = _driver_name(fragment)
        if not name:
            continue
        parts = name.split()
        position = _POSITION.search(fragment)
        points = _POINTS.search(fragment)
        team = re.search(r"standingsRow__teamLine__[^>]*>([^<]+)<", fragment)
        nation = re.search(r"standingsRow__nationCode__[^>]*>([^<]+)<", fragment)
        rows.append(
            {
                "driverPosition": int(position.group(1)) if position else None,
                "driverFirstName": parts[0] if parts else "",
                "driverLastName": " ".join(parts[1:]) if len(parts) > 1 else name,
                "driverPoints": _number(points.group(1) if points else ""),
                "driverTeamName": html_lib.unescape(team.group(1)).strip() if team else "",
                "driverCountry": nation.group(1).strip() if nation else "",
                "driverName": name,
            }
        )
    return rows


def _teams(page: str) -> list[dict[str, Any]]:
    rows = []
    for fragment in _TEAM_ROW.findall(page):
        position = _POSITION.search(fragment)
        points = _POINTS.search(fragment)
        link = re.search(r'href="/en/teams/([^"]+)"[^>]*>([^<]+)<', fragment)
        round_points = [_number(value) for value in _ROUND_POINTS.findall(fragment)]
        rows.append(
            {
                "teamPosition": int(position.group(1)) if position else None,
                "teamName": html_lib.unescape(link.group(2)).strip() if link else "",
                "teamId": link.group(1) if link else "",
                "teamPoints": _number(points.group(1) if points else ""),
                "teamRaceStandings": [
                    {"raceSequence": i + 1, "racePoints": value} for i, value in enumerate(round_points)
                ],
            }
        )
    return rows


def _driver_name(fragment: str) -> str:
    link = re.search(r'href="/en/drivers/[^"]+"[^>]*>([^<]+)<', fragment)
    if link:
        return html_lib.unescape(link.group(1)).strip()
    # Result rows sometimes put the name in the row header without the profile link
    # sitting next to the position. Fall back to the first substantial text node.
    text = " ".join(_text(fragment).split())
    return text


def _number(raw: str) -> int | str:
    text = raw.strip()
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text
