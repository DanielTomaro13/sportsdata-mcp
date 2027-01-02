"""Formula E HTML decoder — the Pulselive JSON host is gone, so the parser is the contract."""

import pytest

from sportsdata_mcp.errors import ToolError
from sportsdata_mcp.formulae_html import decode_formulae_html, rewrite_formulae_request

_STANDINGS = """
<html><head><title>S12</title></head><body>
<script>{"id":"12","text":"S12 (2026)","href":"/en/results-and-standings?season=12"}
{"id":"13","text":"2027 Season","href":"/en/results-and-standings?season=13"}</script>
</body></html>
"""

_DRIVERS = """
<table><tr data-testid="standings-row-driver">
<th class="standingsRow_standingsRow__position__x">1</th>
<td><a href="/en/drivers/pascal-wehrlein">Pascal Wehrlein</a>
<span class="standingsRow_standingsRow__nationCode__x">DEU</span>
<span class="standingsRow_standingsRow__teamLine__x">PORSCHE FORMULA E TEAM</span></td>
<td class="standingsRow_standingsRow__points__x">169</td>
</tr></table>
"""

_TEAMS = """
<table><tr data-testid="standings-row-team">
<th class="standingsRow_standingsRow__position__x">1</th>
<td><a href="/en/teams/jaguar-tcs-racing">JAGUAR TCS RACING</a></td>
<td><span class="standingsRow_standingsRow__roundPoints__x">19</span></td>
<td class="standingsRow_standingsRow__points__x">288</td>
</tr></table>
"""

_CALENDAR = """
<a href="/en/results-and-standings?season=12&amp;round=17-london">London</a>
<script type="application/ld+json">
{"@type":"SportsEvent","name":"R17 London E-Prix","sport":"Auto Racing","startDate":"2026-08-16",
"location":{"address":{"addressLocality":"London","addressCountry":"GB"}}}
</script>
"""


def test_championships_mark_the_latest_season_without_rows_future():
    body = decode_formulae_html(_STANDINGS, "https://www.fiaformulae.com/en/results-and-standings", "formulae_championships")
    assert body["championships"][-1] == {"id": "13", "name": "2027 Season", "status": "Future"}
    assert body["championships"][0]["status"] == "Past"


def test_driver_and_team_rows_keep_the_documented_keys():
    drivers = decode_formulae_html(_DRIVERS, "https://www.fiaformulae.com/en/results-and-standings?season=12&tab=drivers", "formulae_driver_standings")
    assert drivers[0]["driverLastName"] == "Wehrlein"
    assert drivers[0]["driverPoints"] == 169
    assert drivers[0]["driverTeamName"] == "PORSCHE FORMULA E TEAM"
    teams = decode_formulae_html(_TEAMS, "https://www.fiaformulae.com/en/results-and-standings?season=12&tab=teams", "formulae_team_standings")
    assert teams[0]["teamRaceStandings"] == [{"raceSequence": 1, "racePoints": 19}]
    assert teams[0]["teamPoints"] == 288


def test_calendar_race_ids_are_season_and_round_slug():
    body = decode_formulae_html(_CALENDAR, "https://www.fiaformulae.com/en/calendar?season=12", "formulae_races")
    assert body["races"][0]["id"] == "12/17-london"
    assert body["races"][0]["city"] == "London"


def test_race_id_rewrites_to_season_and_round():
    url, params = rewrite_formulae_request("/en/results-and-standings", {"raceId": "12/17-london"})
    assert url == "/en/results-and-standings"
    assert params == {"season": "12", "round": "17-london"}
    with pytest.raises(ToolError):
        rewrite_formulae_request("/en/results-and-standings", {"raceId": "not-a-race"})
