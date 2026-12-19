# Weather-Aware Truck Routing

Helps a truck driver pick the safest route from weather, load weight and travel time.
React + TypeScript frontend (in progress), Django + DRF backend.

## Backend setup

Requires Python 3.12.

```bash
cd backend
python -m venv .venv            # or: uv venv --python 3.12 .venv
.venv/Scripts/activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then set TOMTOM_API_KEY
python manage.py runserver
python -m pytest                # all tests, no network needed
```

### Deployment note

Run gunicorn with a single worker and several threads:

```bash
gunicorn config.wsgi --workers 1 --threads 4
```

The cache is Django's in-memory `LocMemCache`, which is per process. One worker
means every request shares the same cache of geocodes and weather; threads still
let requests run concurrently while they wait on outside APIs.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness check |
| GET | `/api/geocode?q=` | US place autocomplete (TomTom fuzzy search, typeahead) |
| POST | `/api/plan` | Routes, checkpoints, risk, ranking and heatmap frames |

`POST /api/plan` body:

```json
{
  "origin": "Chicago, IL",
  "destination": {"label": "Denver, CO", "lat": 39.7385, "lon": -104.9849},
  "departure": "2026-12-19T06:00:00-06:00",
  "load_lb": 42000,
  "interval_miles": 25
}
```

A sample response for Chicago, IL to Denver, CO is in
[docs/samples/plan-chicago-denver.json](docs/samples/plan-chicago-denver.json).

Errors return `{"error": "..."}` (plus `"fields"` for validation):
400 invalid input, 422 place or route not found, 502 an outside service failed,
504 an outside service timed out.

## External APIs

- **TomTom Routing v1** `calculateRoute`: `travelMode=truck`, `vehicleCommercial=true`,
  `vehicleWeight` (kg), `maxAlternatives=2`, `departAt`, `routeType=fastest`,
  `traffic=true`, `report=effectiveSettings`, `instructionsType=coded`.
  The response's effective settings are returned per route to show truck mode and weight were applied.
- **TomTom Search** fuzzy search: `typeahead=true`, `countrySet=US`.
- **Open-Meteo** forecast (no key): hourly `wind_speed_10m`, `rain`, `showers`, `snowfall`,
  `wind_speed_unit=mph`, `precipitation_unit=inch`, `forecast_days=7`, many points per request.

## Risk rules

Levels: Low 0, Moderate 1, High 2, Severe 3, No Travel 4.

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | < 25 | 25 to < 35 | 35 to < 45 | 45 to < 55 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10 to < 0.25 | 0.25 to < 0.50 | 0.50 to ≤ 1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5 to < 1.0 | 1.0 to < 2.0 | 2.0 to ≤ 3.0 | > 3.0 |

Load rules raise the wind level only: wind ≥ 55 mph is No Travel for any load;
45 to < 55 mph with load > 30,000 lb is No Travel; 35 to < 45 mph with load > 40,000 lb is Severe.
A checkpoint's level is the worst of wind (after load rules), rain and snow.

Routes are ranked with No Travel routes last, then by fewest Severe miles, fewest High miles,
lowest distance-weighted average risk, and shortest travel time.

The risk engine (`backend/routing/risk`) is pure Python with no Django or I/O, and is fully unit tested.

## Assumptions and decisions

From the specification:

- A value on a boundary shared by two classes takes the higher class (25 mph wind is Moderate).
- Checkpoints are placed every 10, 25 or 50 miles (default 25), plus origin and destination.
  Each segment between checkpoints takes the worse endpoint's level.
- Checkpoint ETA = departure + cumulative route travel time at that point; weather is taken
  from the forecast hour nearest the ETA. An ETA outside the forecast is marked "no forecast", never guessed.
- If TomTom returns fewer than 3 routes, the missing ones are requested through a via point
  offset from the main route's midpoint and marked "generated alternative".
- Weather points are rounded to 0.1° (about 7 miles) and deduplicated; each point's forecast is cached for the current UTC hour, geocodes for 24 hours.
- Input limits: load 1 to 80,000 lb; departure within the next 48 hours.

Decisions the specification does not cover:

1. **Open upper bounds stay in the lower class.** Rain of exactly 1.00 in/hr and snow of exactly
   3.0 in/hr are Severe, because the brief says No Travel is "> 1.00" and "> 3.0". These edges are not shared.
2. **No-forecast checkpoints never hide a known hazard.** A segment with one forecast endpoint takes that
   endpoint's level. Only a segment with no forecast at either end counts as no-forecast miles, and those
   miles are left out of the average risk. Ranking does not penalize them.
3. **Average risk is compared at 3 decimals** in the ranking, so float noise cannot decide a tie.
   Miles are compared at 0.1 mile as specified.
4. **Ties:** when two conditions share the worst level the reported cause is wind, then rain, then snow.
   Routes equal on every ranking key keep TomTom's order. A route with no known average risk sorts after one with.
5. **An ETA exactly halfway between two forecast hours uses the later hour.** "Outside the forecast"
   means more than 30 minutes before the first hour or after the last.
6. **The cache is in-memory (`LocMemCache`)**, so the backend runs one gunicorn worker (see Deployment note).
   It is lost on restart.
7. **No database, auth or admin.** The API is stateless; `DJANGO_SECRET_KEY` is required unless `DJANGO_DEBUG=true`.
8. **Rain is Open-Meteo `rain` + `showers`, not `precipitation`.** Open-Meteo's `precipitation` includes the water
   equivalent of snowfall, so using it would count snow twice (once as snow, once as rain).
9. **`vehicleWeight` is the load weight in kg**, as specified. The tractor's own weight is not added.
10. **ETAs along the route** are interpolated linearly between TomTom's guidance instructions, which give the
    travel time to each instruction point. Mile markers are scaled so they match TomTom's reported route length.
11. **Departures up to 15 minutes in the past are accepted** (a "now" departure ages while the form is filled in).
    TomTom rejects past `departAt` values, so it is sent as the later of the departure and now + 1 minute.
12. **Origin and destination** may be free text (the best TomTom match is used) or `{lat, lon, label}` from autocomplete.
13. **Generated alternatives** use via points perpendicular to the main route at its midpoint, offset by 15% then 30% of
    the straight-line distance, left then right. A result that matches an existing route (length and time within 1%
    and within 2 km at 25/50/75% of the way) is discarded. If TomTom cannot route through any via point, fewer than
    3 routes are returned.
14. **Heatmap:** hour 0 is the departure time rounded to the nearest hour, and frames run to hour 48. The grid covers the
    routes' corridor with a spacing that is a multiple of 0.1° (about 30 cells along the longer side, 0.1° to 1.0°),
    keeping points within 1.5 cells of a route. Each point's value is a continuous score from 0 to 4 whose whole part
    is the risk level, load rules included, so heatmap colours match the legend.
15. **Route geometry** is simplified to about 50 m and each segment refers to an index range of it, which keeps the
    response small (about 175 KB for Chicago to Denver, three routes, 49 heatmap frames).
16. **Routes are not cached**, because traffic-aware travel times depend on the departure. A repeated plan therefore
    still makes one TomTom routing call.
17. **Times in the response use the departure's UTC offset**, so ETAs read naturally for the driver.

## Limits

- TomTom and Open-Meteo free tiers have daily request limits; Open-Meteo counts each location in a
  multi-location request. A cold Chicago to Denver plan asks for 425 weather points in 5 requests.
- Weather is a forecast at about 7-mile resolution and hourly steps; it is not a road-condition report.
- Measured locally for Chicago to Denver: cold plan 8 external calls in about 8.8 s; repeated plan 1 call in about 5.5 s,
  nearly all of it TomTom computing three truck routes.
