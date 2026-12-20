# OpenWEC API Documentation

Reference for **`api.openwec.com/api/v1`** — open endurance-motorsport results,
stint analytics, lap-by-lap timing gaps, race-control logs and driver directory
derived from Al Kamel Systems timing feeds. Covers five major sportscar championships:

- **WEC** — FIA World Endurance Championship (including the 24 Hours of Le Mans, seasons back to 2012)
- **IMSA** — IMSA WeatherTech SportsCar Championship (Daytona 24h, Sebring 12h, Petit Le Mans)
- **ELMS** — European Le Mans Series
- **ALMS** — Asian Le Mans Series
- **LMC** — Michelin Le Mans Cup

Live-verified **2026-12-20** across all nine keyless endpoints exposed in `openwec.yaml`.

## Host & Auth

| Setting | Value |
|---|---|
| **Base URL** | `https://api.openwec.com/api/v1` |
| **Auth** | **None** (`type: none`, `requires_user_key: false`) |
| **Response Format** | Top-level JSON arrays (`[...]`) on every endpoint |
| **Rate Limit** | Default 3 rps in `openwec.yaml` |

OpenWEC's core navigation, session results, stints, gaps, race-control and driver
search endpoints work without any API key and belong in the `free` preset. Endpoints
that require a paid/registered API key (such as `/pace`, which returned HTTP `401`) or
unreliable aggregate endpoints (`/season/stats`, which timed out) are deliberately not
modelled here.

## Hierarchical ID Model & Discovery Workflow

OpenWEC uses a strict four-level hierarchy to discover a `session_id`, and then hangs
all session-level analytics directly off `/sessions/{session_id}/...`:

```
openwec_series()                                    → series_key ("WEC", "IMSA", "ELMS", "ALMS", "LMC")
  └─ openwec_seasons(series_key)                    → year (e.g. 2025; WEC runs back to 2012)
       └─ openwec_events(series_key, year)          → event_id (e.g. 102 = 2025 WEC Round 1 Losail)
            └─ openwec_sessions(series_key, year, event_id)  → session_id (FP, Quali, Hyperpole, Race)
                 ├─ openwec_session_results(session_id)      → full multi-class classification
                 ├─ openwec_session_stints(session_id)       → pit-stop / stint intervals per car
                 ├─ openwec_session_gaps(session_id)         → per-lap lap_time_s & cumulative_s
                 └─ openwec_session_race_control(session_id) → Safety Car, FCY & flag lap spans

openwec_drivers_search(name="Conway")               → driver id, nationality, FIA/IMSA rating
```

**Important routing trap:** listing sessions MUST use the full nested path
`/series/{series_key}/seasons/{year}/events/{event_id}/sessions`. The shorter flat path
`/events/{event_id}/sessions` returns HTTP `404 Not Found` (verified live).

## Tools

All nine tools live in the single `openwec.racing` group (matching `motogp.racing`,
`formulae.racing` and `nascar.racing`).

| Tool | Group | Capabilities | What It Returns |
|---|---|---|---|
| `openwec_series` | `openwec.racing` | `sport.competitions_list` | All 5 endurance series (`id`, `key`, `name`: WEC, IMSA, ELMS, ALMS, LMC). |
| `openwec_seasons` | `openwec.racing` | `ref.seasons` | Every season for a `series_key` with `id`, `raw_id`, integer `year` and `label`. |
| `openwec_events` | `openwec.racing` | `sport.fixtures_by_date` | Race weekends for a `(series_key, year)` with `id` (`event_id`), `raw_id`, `name` and `round`. |
| `openwec_sessions` | `openwec.racing` | `ref.rounds` | Practice, qualifying, hyperpole and race sessions for an event (`id`, `raw_id`, `name`, `session_type`, `session_at`). |
| `openwec_session_results` | `openwec.racing` | `sport.match_detail`, `stats.player_match` | Multi-class session classification: `position`, `car_number`, `car_class`, `vehicle`, `team`, `tyre_supplier`, `laps`, `total_time`, `best_lap_time`. |
| `openwec_session_stints` | `openwec.racing` | `stats.advanced_metrics` | Stint and pit-cycle records per car: `car_number`, `car_class`, `team`, `stint_number`, `start_lap`, `end_lap`. |
| `openwec_session_gaps` | `openwec.racing` | `stats.advanced_metrics` | Lap-by-lap timing table: `lap_number`, `car_number`, `car_class`, `lap_time_s`, `cumulative_s`. |
| `openwec_session_race_control` | `openwec.racing` | `sport.commentary`, `stats.play_by_play` | Neutralisation and flag intervals: `flag`, `label`, `start_lap`, `end_lap`, `duration_laps`. |
| `openwec_drivers_search` | `openwec.racing` | `ref.players` | Driver search results matching `name`: `id`, `first_name`, `last_name`, `country`, `imsa_driver_rating`. |

## Units, Shapes & Gotchas

| Symptom / Detail | Explanation & Guidance |
|---|---|
| **Every response is a top-level JSON array** | Unlike enveloped APIs, every OpenWEC endpoint returns `[...]` directly — do not look for a `data` or `results` wrapper key. |
| **HTTP 422 on driver search** | `openwec_drivers_search` requires the query parameter `name` (`?name=Conway`). Passing `q` fails FastAPI validation with `422 Unprocessable Entity`. |
| **HTTP 404 on flat `/events/{id}/sessions`** | Always pass `series_key`, `year` and `event_id` to `openwec_sessions`. |
| **Multi-class racing (`car_class`)** | Endurance races run multiple classes simultaneously (e.g. `HYPERCAR`, `LMGT3`, `LMP2`, `GTP`, `GTD PRO`, `GTD`). Overall `position` spans all classes — filter or group by `car_class` to compute class podiums and class gaps. |
| **Timing units in `openwec_session_gaps`** | `lap_time_s` and `cumulative_s` are floating-point durations in **seconds** (not `MM:SS.mmm` strings), ready for direct delta calculations against the leader or class leader. |
| **Large `gaps` payloads on 6h–24h races** | A 24-hour race with 60+ cars × 350+ laps produces tens of thousands of rows in `openwec_session_gaps`. Inspect `openwec_session_results`, `openwec_session_stints` and `openwec_session_race_control` first, and consider setting `providers.openwec.max_response_bytes` when exploring 24h events. |
| **`imsa_driver_rating` categorisation** | Driver records expose FIA/IMSA categorisation ratings (`Platinum`, `Gold`, `Silver`, `Bronze`), which govern Pro-Am lineup rules in LMGT3, LMP2 and GTD. |
| **Car-level vs driver-level rows** | Because 2–4 drivers share one endurance car across a race, classification and gap rows are keyed by `car_number` rather than a single driver ID. |

## Cross-Provider Comparison

OpenWEC expands the catalogue's motorsport coverage into **endurance sportscar racing**,
joining `openf1` (F1 telemetry), `jolpicaf1` (F1 history 1950→), `motogp`, `formulae`
and `nascar` across shared capability tags:

- **`sport.competitions_list` / `ref.seasons` / `sport.fixtures_by_date`** — `openwec_series`,
  `openwec_seasons` and `openwec_events` align with `motogp_seasons`, `formulae_championships`,
  `jolpicaf1_races` and `openf1_meetings`.
- **`sport.match_detail` / `stats.player_match`** — `openwec_session_results` pairs with
  `openf1_session_result`, `motogp_session_classification` and `nascar_weekend_feed`.
- **`stats.advanced_metrics`** — `openwec_session_stints` and `openwec_session_gaps` mirror
  `openf1_stints`, `openf1_laps` and `openf1_intervals` for pit-strategy and race-pace work.
- **`sport.commentary` / `stats.play_by_play`** — `openwec_session_race_control` is the
  endurance counterpart to `openf1_race_control`, capturing Safety Car and Full Course
  Yellow neutralisations that shape pit windows.

## Not Modelled

- **`/sessions/{session_id}/pace`** — returned HTTP `401 Unauthorized` during live
  verification (requires an OpenWEC API key); excluded so `openwec` stays 100% keyless.
- **`/season/stats`** — timed out during live verification; excluded to protect reliability.
