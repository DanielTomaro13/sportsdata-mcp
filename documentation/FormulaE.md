# Formula E API Documentation

Reference for the official Formula E pages on **`www.fiaformulae.com`**. The
all-electric championship from its first season (2014-15). No key.
Probed live 2027-01-02.

> The previous JSON host, `api.formula-e.pulselive.com`, stopped completing TLS.
> The site now server-renders seasons, calendars and standings. The tools parse
> that HTML and still return JSON.

## Championship, not season

A season id is the site's numeric season (`12` = S12 / 2026). The old championship
uuids retired with the JSON API. `formulae_championships` is always the first
call and every other tool takes its `championshipId`. A race id is
`{season}/{round-slug}`, for example `12/17-london`.

Each championship carries `status`: `Past`, `Live` or `Future` — useful for picking a
completed season when you want stable data.

## Two response shapes, and they disagree

This is the parsing trap:

```jsonc
// races — WRAPPED
{"pageInfo": {…}, "races": [ … ]}

// standings — TOP-LEVEL ARRAY
[{"driverPosition": 1, "driverLastName": "Rowland", …}]
```

Assuming one shape for both is the usual error here.

## Tools

| Tool | Returns | Capability |
|---|---|---|
| `formulae_championships` | Every season with numeric id and status | `ref.seasons` |
| `formulae_races` | Race calendar for one season, or the current season | `sport.fixtures_by_date` |
| `formulae_race` | One race's classification | `sport.match_detail` |
| `formulae_driver_standings` | Drivers' championship | `stats.ladder` |
| `formulae_team_standings` | Teams' championship + per-race points | `stats.ladder` |

## Race results

`formulae_race` reads the official results page and returns `classification`
(`position`, `driverName`) when the session has a result. `formulae_team_standings`
still includes `teamRaceStandings`, each team's points race by race.

## Gotchas

| Symptom | Cause |
|---|---|
| **Old uuid rejected** | Season ids are numeric now (`12`), from `formulae_championships`. |
| **Race id rejected** | Use `{season}/{round-slug}` from `formulae_races`, e.g. `12/17-london`. |
| **Empty current standings** | The latest season has no rows until its first race. |
| **Standings have no `data` key** | They're top-level arrays; only races are wrapped. |
| **No race results** | Not on this host — see above. |
| **A championship with no standings** | `status: "Future"` — it hasn't started. |

## Cross-provider comparison

- `stats.ladder` → both standings tools alongside `motogp_standings` and
  `jolpicaf1_driver_standings`. The `motorsport` preset enables F1, MotoGP, Formula E
  and NASCAR together.
- `sport.fixtures_by_date` → `formulae_races` alongside the other three motorsport
  calendars.
- Driver ids are Formula E uuids. Several drivers appear in F1 history too, but the
  ids don't join — match on surname.

## Not modelled

- **Session results** (practice/qualifying) — the `hasSessionResults` flag exists but
  the payload isn't served on this host, same as race results.
- **Live timing** — a separate real-time surface.
- **News and media** — not sports data.
