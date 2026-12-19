<p align="center">
  <img src="docs/logo.svg" alt="Weather-Aware Truck Routing logo" width="112">
</p>

<h1 align="center">Weather-Aware Truck Routing</h1>

<p align="center">
  Pick the safest way there.<br>
  Compares three truck routes using forecast wind, rain and snow at the hour the truck reaches each point, the weight of the load and the travel time, then recommends one and explains why.
</p>

<p align="center">
  <a href="https://weather-aware-truck-routing-livid-two.vercel.app/"><img alt="Live demo" src="https://img.shields.io/badge/live%20demo-open%20the%20app-0d5c75?logo=vercel&logoColor=white"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Django" src="https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white">
  <img alt="Backend tests" src="https://img.shields.io/badge/backend%20tests-892%20passing-2E7D32">
  <img alt="Frontend tests" src="https://img.shields.io/badge/frontend%20tests-23%20passing-2E7D32">
</p>

<p align="center">
  <img src="docs/screenshots/4-heatmap.png" alt="Denver to Salt Lake City: the recommended southern route avoids a Severe and No Travel wind band over Wyoming, shown on the 48-hour heatmap" width="860">
</p>

## Live demo

| | |
| --- | --- |
| **App** | https://weather-aware-truck-routing-livid-two.vercel.app/ |
| **API** | https://weather-aware-truck-routing-7bqv.onrender.com/api/health |

Click one of the two example trips under the form to see a full plan in a few seconds.

> The API runs on Render's free plan, which sleeps after 15 idle minutes. If it's asleep, the page shows "Waking up the server…" and the first request can take about a minute.

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [API](#api)
- [Risk rules](#risk-rules)
- [Assumptions and decisions](#assumptions-and-decisions)
- [Performance](#performance)
- [Deployment](#deployment)
- [Tech stack](#tech-stack)
- [Known limitations](#known-limitations)

## Features

### Plan a trip
- **US places with autocomplete**, or one click on an example trip: *Denver, CO to Salt Lake City, UT (45,000 lb)* and *Chicago, IL to Denver, CO (20,000 lb)*.
- **Departure in the origin's local time.** The field's hint shows the zone, e.g. "Local time at the origin (MST)". The departure can be up to 48 hours ahead.
- **Load** from 1 to 80,000 lb, and a **weather interval** of 10, 25 or 50 miles.
- **Step-by-step progress** while the plan is built: finding routes, getting weather, scoring.

### Three real truck routes
- **TomTom truck routing** with traffic, the departure time and the gross vehicle weight. Each route returns TomTom's *effective settings* as proof that truck mode and the weight were applied.
- **Always three when possible.** If TomTom returns fewer, more routes are requested through via points and marked "generated alternative".

### Weather where and when the truck will be
- **Checkpoints** every N miles, plus the origin and the destination. Each has an ETA taken from TomTom's travel times along the route.
- **Forecast for the hour of arrival** at each checkpoint (Open-Meteo, hourly wind, rain and snow). An ETA beyond the forecast is marked *no forecast*, never guessed.

### Risk and ranking
- **Five levels:** Low, Moderate, High, Severe and No Travel, from the brief's thresholds and load rules.
- **Each checkpoint explains itself:** its popup shows the ETA, the forecast and the rule that set its level ("wind 45-54 mph with load > 30,000 lb is No Travel").
- **Ranked routes.** No Travel routes go last; then the ranking compares Severe miles, High miles, average risk and travel time. A one-sentence reason explains the pick.

### Map and route identity
- **Route lines coloured by risk**, with numbered badges (1, 2, 3) that match the cards.
- **Hover a card or a route line** to highlight that route and dim the others. **Click** either to zoom to that route; click again to show all routes. On desktop, the selected route's card scrolls into view.
- **Clickable checkpoints:** the cursor turns into a pointer over a dot, a tooltip names the route, mile and level, and a click opens the weather details.
- **Legend**, checkpoint popups and a free OpenFreeMap basemap.

### 48-hour risk heatmap
- **The weather across the corridor**, hour by hour from departure to 48 hours later, coloured by risk level.
- **Slider and play button at 60 fps.** All 49 hours are already in memory, so moving the slider never makes a request.
- A caption under the slider explains the difference: *the heatmap shows conditions at the selected hour; the route colours show the weather when the truck reaches each checkpoint.*

### Built to hold up
- **Every time in the origin's time zone**, with its abbreviation ("Sat, 11:13 am MST").
- **Phone layout:** the map sits on top and the form and cards below, with a compact slider bar.
- **Friendly errors:** validation messages on the fields, and "Weather service is busy, try again in a minute" when Open-Meteo rate-limits.
- **Server wake-up check:** the page pings the API as soon as it opens and says so if the free server is still starting.
- **Installable as an app (PWA):** a web app manifest and icons, so Chrome, Edge and Android offer "Install", and iOS can add it to the home screen. It still needs a connection, because routes and weather are live.
- **Caching:** whole plans for 10 minutes, weather per point for the hour, geocodes for 24 hours and time zones for 30 days.

## Screenshots

| | |
|:---:|:---:|
| <img src="docs/screenshots/3-routes.png" width="420"><br>Recommendation panel and ranked routes | <img src="docs/screenshots/8-hover-highlight.png" width="420"><br>Hover a route line: highlighted, with a tooltip |
| <img src="docs/screenshots/5-checkpoint-popup.png" width="420"><br>Checkpoint popup: why it's No Travel | <img src="docs/screenshots/9-selected-zoom.png" width="420"><br>Click a line or card: route selected, card in view |
| <img src="docs/screenshots/2b-progress-weather.png" width="420"><br>Planning progress | <img src="docs/screenshots/1-empty.png" width="420"><br>Empty state with example trips |
| <img src="docs/screenshots/10-weather-busy.png" width="420"><br>Weather service busy | <img src="docs/screenshots/11-waking-server.png" width="300"><br>Waking up the server |
| <img src="docs/screenshots/6-phone-map.png" width="260"><br>Phone: map and slider | <img src="docs/screenshots/12-phone-results.png" width="260"><br>Phone: recommendation and cards |
| <img src="docs/screenshots/7-phone-form.png" width="260"><br>Phone: form | |

## How it works

```
 Browser                          POST /api/plan (Django)                         Browser
 ───────                          ───────────────────────                         ───────
 Origin, destination,             1. Resolve places (TomTom Search)               Route cards + reason
 departure (origin's local           and the origin's time zone (Open-Meteo)      Route lines, badges,
 time), load, interval            2. Round departure to 15 min ──► plan cache?    checkpoints, popups
        │                         3. TomTom truck routing: 3 routes                      │
        └────────────────────►       (+ via points if fewer)                             ▼
                                  4. Checkpoints every N miles, ETAs from         49 heatmap frames turned
                                     TomTom's travel times                        into typed arrays once;
                                  5. Weather for checkpoints + heatmap grid,      the slider only switches
                                     0.1° dedupe, batches of 100, cached 1 h      between them (60 fps)
                                  6. Pure risk engine: levels, segments,
                                     miles per level, ranking, reason
                                  7. Heatmap: risk score per grid point,
                                     hours 0-48 ─────────────────────────────►
```

## Project structure

```
backend/                       Django 6 + Django REST framework, no database
├── config/settings.py         All settings from environment variables
├── routing/
│   ├── risk/                  Pure Python risk engine: no Django, no I/O
│   │   ├── conditions.py      Bands, load rules, checkpoint level and its cause, 0-4 score
│   │   ├── route.py           Checkpoint miles, segments, miles per level, average risk
│   │   ├── ranking.py         Ranking keys and the one-sentence reason
│   │   └── forecast.py        Nearest forecast hour, "no forecast" outside it
│   ├── clients/               TomTom and Open-Meteo over one HTTP client (timeouts, call counts,
│   │                          errors that never contain URLs, which carry the API key)
│   ├── geo.py                 Distances, interpolation along a path, simplification
│   ├── planner.py             One trip: routes → checkpoints and ETAs → weather → risk → ranking → heatmap
│   ├── heatmap.py             The corridor grid for the heatmap
│   └── serializers.py, views.py   Input validation, the four endpoints, the plan cache
└── tests/                     risk/ (pure engine) and api/ (clients, planner, views, no network)

frontend/                      Vite + React 19 + TypeScript (strict) + Material UI
├── public/                    Favicon, PWA manifest and icons, link-preview image
└── src/
    ├── App.tsx                Page layout, request state, hovered and selected route
    ├── components/            Form with examples, progress steps, route cards, server wake-up
    ├── map/                   MapLibre map + deck.gl layers, heatmap frames, slider, legend, popup
    ├── api/                   Typed API client
    ├── test/                  Test setup and a small plan fixture (from docs/samples)
    └── **/*.test.ts(x)        Vitest tests next to the code they cover

docs/                          Brief, logo, sample responses, screenshots
docker-compose.yml             Local run of both services with Docker (backend/Dockerfile, frontend/Dockerfile)
render.yaml                    Render Blueprint for the API
frontend/vercel.json           Vercel build settings
```

## Getting started

### Requirements

- Python 3.12
- Node 20.19+ or 22.12+ (the frontend tests need Node 22.13+)
- A TomTom API key (the free tier is enough). Open-Meteo and OpenFreeMap need no key.

### Run

Backend:

```bash
cd backend
python -m venv .venv            # or: uv venv --python 3.12 .venv
.venv/Scripts/activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then set TOMTOM_API_KEY
python manage.py runserver      # http://127.0.0.1:8000
```

Frontend, in a second terminal:

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173, proxies /api to port 8000
```

### Run with Docker

The only requirement is Docker (with Compose). One command builds and starts both services:

```bash
cp backend/.env.example backend/.env    # then set TOMTOM_API_KEY
docker compose up --build               # app: http://localhost:8080, API: http://localhost:8000
```

Then open http://localhost:8080.

- **Backend:** runs with the same gunicorn command as Render (1 worker, 4 threads, because the cache is in memory). It reads `backend/.env` when it starts, so the key is never copied into an image.
- **Frontend:** is built with `VITE_API_URL=http://localhost:8000` and served by nginx.
- **CORS:** the compose file sets `CORS_ALLOWED_ORIGINS` so the API accepts requests from port 8080.

### Configuration

Backend (`backend/.env`, ignored by git; see [`backend/.env.example`](backend/.env.example)):

| Variable | Purpose |
| --- | --- |
| `TOMTOM_API_KEY` | TomTom Routing and Search |
| `DJANGO_SECRET_KEY` | Required unless `DJANGO_DEBUG=true` |
| `DJANGO_DEBUG` | `true` for local development |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts (Render's own hostname is added automatically) |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins |

Frontend (see [`frontend/.env.example`](frontend/.env.example)):

| Variable | Purpose |
| --- | --- |
| `VITE_API_URL` | The API's base URL. Leave empty in development, where Vite proxies `/api`. It is built into the public JavaScript, so never put secrets in `VITE_` variables. |

### Tests

```bash
cd backend && python -m pytest                              # 892 tests, about 10 s, no network
cd frontend && npm test                                     # 23 tests, Vitest + Testing Library in jsdom
cd frontend && npx tsc -b && npm run lint && npm run build
```

- **`tests/risk/`** covers the pure risk engine:
  - every band edge for wind, rain and snow;
  - the load rules;
  - segments and distance weighting;
  - the ranking keys and their tie-breaks;
  - the nearest forecast hour.

  One test checks that the package imports nothing from Django or the network.
- **`tests/api/`** covers the clients, the planner and the views, with TomTom and Open-Meteo replaced by fakes; a fixture blocks real network access. It tests:
  - request parameters;
  - gross vehicle weight;
  - snowfall units, against a recorded response;
  - generated alternatives;
  - "no forecast" past the forecast's end;
  - plan caching;
  - validation errors;
  - time zones;
  - the 429 retry and the "busy" error.
- **Frontend tests** (`frontend/src/**/*.test.ts(x)`) render the components around the map with a small fixture shaped like [`docs/samples/plan-denver-slc.json`](docs/samples/plan-denver-slc.json). The MapLibre/deck.gl canvas itself is not rendered in jsdom. They cover:
  - route cards: distance, drive time, arrival, miles per level, average risk, the Recommended and No Travel badges, ranking order and the reason;
  - the legend: five levels and "No forecast";
  - the heatmap slider and play button: they change the hour and time label with no network request (`fetch` and `XMLHttpRequest` are spied on);
  - the checkpoint popup: ETA, forecast hour, wind, rain and snow, and the "Why" rule;
  - duration, miles and time-zone formatting.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness check (used by Render and the page's wake-up check) |
| GET | `/api/geocode?q=` | US place autocomplete (TomTom fuzzy search, typeahead) |
| GET | `/api/timezone?lat=&lon=` | IANA time zone of a point (the form uses it for the origin) |
| POST | `/api/plan` | Routes, checkpoints, risk, ranking and heatmap frames |

`POST /api/plan` body:

```json
{
  "origin": "Chicago, IL",
  "destination": {"label": "Denver, CO", "lat": 39.7385, "lon": -104.9849},
  "departure": "2026-12-19T07:00",
  "load_lb": 20000,
  "interval_miles": 25
}
```

- **Departure.** Without a UTC offset it is local time at the origin. With one (e.g. `2026-12-19T13:00:00Z`) it is used as given.
- **Times in the response** are all in the origin's zone. The `request` block contains `timezone` (e.g. `America/Chicago`) and `timezone_abbreviation` (e.g. `CST`).

Sample responses:

- [Chicago, IL to Denver, CO](docs/samples/plan-chicago-denver.json), 20,000 lb.
- [Denver, CO to Salt Lake City, UT](docs/samples/plan-denver-slc.json), 45,000 lb. When that sample was taken, Route 2 had two Severe checkpoints on I-80 in Wyoming: wind of 35 to 44 mph becomes Severe under the load rule for more than 40,000 lb.

Errors return `{"error": "..."}`, plus `"fields"` for validation errors and `"code"` where the UI needs to tell cases apart:

| Status | Meaning |
| --- | --- |
| 400 | Invalid input |
| 422 | Place or route not found |
| 502 | An outside service failed |
| 503 | `code: "weather_busy"`: Open-Meteo rate limit, still refused after one retry |
| 504 | An outside service timed out |

### External APIs

- **TomTom Routing v1 `calculateRoute`** with:
  - `travelMode=truck`, `vehicleCommercial=true`
  - `vehicleWeight` (gross, kg)
  - `maxAlternatives=2`, `departAt` (UTC), `routeType=fastest`, `traffic=true`
  - `report=effectiveSettings`, `instructionsType=coded`
- **TomTom Search** (fuzzy search) with `typeahead=true` and `countrySet=US`, for the autocomplete and for free-text places.
- **Open-Meteo Forecast**, which needs no key:
  - Hourly `wind_speed_10m`, `rain`, `showers` and `snowfall`, with `wind_speed_unit=mph`, `precipitation_unit=inch` and `forecast_days=7`. Each request covers many locations.
  - With `precipitation_unit=inch`, `snowfall` is snow depth in inches (Open-Meteo's centimetres divided by 2.54), not water equivalent. This was checked against the live API: an hour with 4.76 cm (1.874 in) of snow had a water equivalent of 6.8 mm. A test on a recorded response pins it.
  - `timezone=auto`, for one point, gives the origin's IANA time zone.
- **OpenFreeMap** provides the Positron basemap style. It needs no key.

## Risk rules

Levels: Low 0, Moderate 1, High 2, Severe 3, No Travel 4.

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | < 25 | 25 to < 35 | 35 to < 45 | 45 to < 55 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10 to < 0.25 | 0.25 to < 0.50 | 0.50 to ≤ 1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5 to < 1.0 | 1.0 to < 2.0 | 2.0 to ≤ 3.0 | > 3.0 |

Load rules raise the wind level only:
- Wind of 55 mph or more is No Travel for any load.
- Wind of 45 to under 55 mph with a load over 30,000 lb is No Travel.
- Wind of 35 to under 45 mph with a load over 40,000 lb is Severe.

A checkpoint's level is the worst of wind (after the load rules), rain and snow.

Routes are ranked in this order:
1. Routes with any No Travel checkpoint go last.
2. Fewest Severe miles.
3. Fewest High miles.
4. Lowest distance-weighted average risk.
5. Shortest travel time.

## Assumptions and decisions

### From the brief

- **Shared boundaries.** A value on a boundary shared by two classes takes the higher class. For example, 25 mph wind is Moderate.
- **Checkpoints.** They are placed every 10, 25 or 50 miles (default 25), plus at the origin and the destination. Each segment between two checkpoints takes the worse endpoint's level.
- **ETA and forecast hour.** A checkpoint's ETA is the departure plus the route's cumulative travel time at that point. Its weather comes from the forecast hour nearest the ETA. An ETA outside the forecast is marked "no forecast", never guessed.
- **Generated alternatives.** If TomTom returns fewer than 3 routes, the missing ones are requested through via points and marked "generated alternative".
- **Weather points.** They are rounded to 0.1° (about 7 miles) and deduplicated.
- **Input limits.** Load is 1 to 80,000 lb. The departure must be within the next 48 hours.

### Risk engine

1. **Open upper bounds stay in the lower class.** Rain of exactly 1.00 in/hr and snow of exactly 3.0 in/hr are Severe, because the brief defines No Travel as "> 1.00" and "> 3.0". These edges are not shared.
2. **No-forecast checkpoints never hide a known hazard.** A segment with one forecast endpoint takes that endpoint's level. Only a segment with no forecast at either end counts as no-forecast miles. Those miles are left out of the average risk, and the ranking does not penalize them.
3. **Average risk is compared at 3 decimals** in the ranking, so floating-point noise cannot decide a tie. Miles are compared at 0.1 mile, as specified.
4. **Ties.**
   - When two conditions share the worst level, the reported cause is wind, then rain, then snow.
   - Routes that are equal on every ranking key keep TomTom's order.
   - A route with no known average risk sorts after a route with one.
5. **An ETA exactly halfway between two forecast hours uses the later hour.** "Outside the forecast" means more than 30 minutes before the first hour or after the last.
6. **Rain is Open-Meteo's `rain` + `showers`, not `precipitation`.** Open-Meteo's `precipitation` includes the water equivalent of snowfall, so using it would count snow twice.

### Routing

7. **TomTom gets the gross vehicle weight; the risk rules get the load.** `vehicleWeight` is the load plus 35,000 lb (a typical empty tractor-trailer), capped at 80,000 lb (the US federal gross limit) and converted to kg. The load rules (over 30,000 lb, over 40,000 lb) use the load alone.
8. **ETAs along the route** are interpolated linearly between TomTom's guidance instructions, which give the travel time to each instruction point. Mile markers are scaled to match TomTom's reported route length.
9. **Departures up to 15 minutes in the past are accepted**, because a "now" departure ages while the form is being filled in. TomTom rejects a past `departAt`, so the backend sends the later of the departure and now + 1 minute.
10. **Origin and destination** may be free text (the best TomTom match is used) or `{lat, lon, label}` from the autocomplete.
11. **Generated alternatives.**
    - **Via points.** They sit perpendicular to the main route at its midpoint. The first two are offset 15% of the straight-line distance, left then right; the next two, 30%.
    - **Duplicates.** A result that matches an existing route is discarded. A match means length and time within 1%, and positions within 2 km at 25%, 50% and 75% of the way.
    - **Too few routes.** If TomTom cannot route through any via point, fewer than 3 routes are returned.
12. **Route geometry** is simplified to about 50 m, and each segment refers to an index range of it. This keeps the response small: about 250 KB for Chicago to Denver, with three routes and 49 heatmap frames.

### Weather budget and caching

13. **Heatmap grid.**
    - **Hours.** Hour 0 is the departure rounded to the hour in the origin's zone, and frames run to hour 48.
    - **Spacing.** The grid covers the routes' corridor, keeping points within 1.5 cells of a route. The spacing is a multiple of 0.1° so the points share the weather cache. It starts at about 20 cells along the longer side and widens by 0.1° until the grid has **at most 120 points**.
    - **Scores.** Each point gets a continuous score from 0 to 4 whose whole part is the risk level, load rules included, so the heatmap colours match the legend.
14. **Weather budget per plan.** Open-Meteo counts every location in a request against its limits (600 per minute, plus hourly and daily caps on the free plan). Checkpoints keep their 0.1° accuracy, and the heatmap gets the 120-point budget. Measured cold plans:

    | Trip (25-mile interval) | Checkpoint points | Heatmap points | Total locations | Open-Meteo requests |
    | --- | --- | --- | --- | --- |
    | Chicago to Denver (3 routes, ~1,000-1,340 mi) | 141 | 115 | 256 + 1 time-zone lookup | 4 |
    | Denver to Salt Lake City (3 routes, ~490-620 mi) | 64 | 99 | 161 + 1 time-zone lookup | 3 |

    Before the budget, Chicago to Denver used 425 locations. Keeping 0.1° checkpoints every 25 miles on three 1,000-mile routes alone needs about 140 points, so long trips cannot get down to 150 in total without coarser checkpoints. A 50-mile interval roughly halves the checkpoint count.
15. **Open-Meteo 429.** A rate-limited request is retried once after 2 seconds. If it is refused again, `/api/plan` returns 503 with `code: "weather_busy"`, and the UI shows "Weather service is busy, try again in a minute."
16. **Whole plans are cached for 10 minutes.**
    - **The key.** It is made of the origin, destination, departure, load and interval.
    - **Departure rounding.** The departure is rounded to the nearest 15 minutes before planning, so a cached plan is exactly the plan for the departure it reports.
    - **Different departures** still share the per-point weather cache (1 hour), but each one makes its own TomTom routing call, because traffic-aware travel times depend on the departure.
    - **Other caches.** Geocodes are kept for 24 hours and time zones for 30 days.
17. **The cache is in memory (`LocMemCache`).** The backend therefore runs one gunicorn worker with 4 threads, so every request shares one cache, and threads still serve requests concurrently while they wait on outside APIs. The cache is lost on restart.
18. **No database, auth or admin.** The API is stateless. `DJANGO_SECRET_KEY` is required unless `DJANGO_DEBUG=true`.

### Time zones

19. **All times use the origin's time zone.**
    - **Which zone.** Open-Meteo provides the zone (`timezone=auto`), and the abbreviation comes from the IANA database (Open-Meteo itself only gives "GMT-7").
    - **The departure field.** Its input is read in that zone. When the origin changes, the default departure (the next quarter hour) is recomputed in the new zone. A departure typed by the user is kept as wall-clock time.
    - **Across zones.** A trip that crosses zones (Chicago to Denver) shows its arrival in the origin's zone, so all the times on the page can be compared directly.

### Frontend

20. **Progress steps follow typical timings.** `/api/plan` is one request, so the steps (finding routes, getting weather, scoring) advance at about 4.5 s and 7.5 s, which matches where the measured time goes. The last step waits for the response.
21. **Heatmap colours are risk levels.** The heatmap averages the scores of nearby points and maps 0 to 5 onto five bands, so a colour means the level of its score. Low is a faint tint, so calm weather still shows the corridor without hiding the map.
22. **Heatmap smoothing.** The blend radius is 3.5 grid cells at every zoom, which hides the cell edges. The weights texture is 512 px; deck.gl's default is 2048 px. Every new frame re-renders this texture:
    - at 2048 px, dragging the slider ran at 33 fps on an Intel UHD 630;
    - at 1024 px it still dropped some frames;
    - at 512 px with the wider radius it holds 60 fps (see [Performance](#performance)).
23. **Route identity.** Each route gets a number badge (1, 2, 3) on its line, matching its card. Labels sit at different fractions of each route (50%, 33%, 67%) so they don't overlap where routes share a road. Highlighting works this way:
    - **Hover and select.** Hovering a card or a route line dims the other routes (only a layer opacity changes) and redraws the hovered route on top. Clicking a card or a line selects the route, which stays highlighted when the pointer leaves.
    - **Map pointer.** deck.gl draws over the map, but MapLibre's canvas receives the mouse, so the pointer cursor is set on that canvas when a line or dot is under the mouse. Clicks count up to 6 px from a line or dot, so the thin lines and small dots are easy to hit.
    - **The heatmap is untouched.** None of this rebuilds the heatmap.
24. **Basemap.** OpenFreeMap's Positron style is free and needs no key. Vite bundles MapLibre 6's worker, which is registered with `setWorkerUrl`; otherwise MapLibre looks for a worker file that the bundler does not emit.
25. **Code splitting.** The map (MapLibre and deck.gl) is loaded lazily in its own chunk, so the form appears before the map is ready:
    - initial JavaScript: 173 KB gzipped;
    - map chunk: 538 KB gzipped.

### Deployment

26. **Deploy security checks.** `manage.py check --deploy` warns about CSRF, X-Frame-Options, HSTS and SSL redirect. The API is JSON-only, with no cookies, sessions or HTML pages, so CSRF and framing do not apply. Render serves HTTPS only and redirects HTTP itself.
27. **Server wake-up.** The page calls `/api/health` as soon as it opens, which starts waking a sleeping server before the user plans a trip. If the server hasn't answered within 2.5 s, the page shows "Waking up the server…" until it does.

## Performance

The heatmap slider and the play button only select one of the 49 frames already in memory:

- **Frames.** They are turned into typed arrays once per plan.
- **Route layers.** Their data is built once per plan.
- **On slider moves.** Only the heatmap layer is replaced; no request is made.

Measured in Microsoft Edge (headless, Intel UHD Graphics 630, 1440 x 900), Denver to Salt Lake City, three routes, 99 heatmap points. Each drag goes across all 49 hours and back:

| | Frames | FPS | Median frame | 95th pct | Worst | Frames > 20 ms | Long tasks | API calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Idle (reference) | 179 | 59.9 | 16.7 ms | 16.8 ms | 16.9 ms | 0 | 0 | 0 |
| Dragging, 3 runs | 1,398 | 59.9 | 16.7 ms | 16.8 ms | 17.6 ms | 0 | 0 | 0 |

The same test with a 1024 px weights texture ran at 58.5 to 59.9 fps, with up to 9 frames over 20 ms per drag, so it was not used.

`/api/plan` timings, measured locally:

| Case | External calls | Time |
| --- | --- | --- |
| Chicago to Denver, cold | 2 search, 1 routing, 1 time zone, 3 weather | about 10 s |
| Denver to Salt Lake City, cold | 2 search, 1 routing, 1 time zone, 2 weather | about 6 s |
| Identical inputs within 10 minutes (plan cache) | 0 | 6 ms |
| New departure, weather cached | 1 routing | about 5.5 s, nearly all of it TomTom computing three truck routes |

The example buttons send coordinates, so they skip the two search calls. On the live deployment, Denver to Salt Lake City took about 7 s cold and under 1 s from the plan cache, measured in the browser.

## Deployment

The backend runs on Render ([`render.yaml`](render.yaml)) and the frontend on Vercel ([`frontend/vercel.json`](frontend/vercel.json)).

| Service | Setting | Value |
| --- | --- | --- |
| Render (backend) | Root directory | `backend` |
| | Build | `pip install -r requirements.txt` |
| | Start | `gunicorn config.wsgi --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT` |
| | Health check | `/api/health` |
| | Environment | `TOMTOM_API_KEY`, `DJANGO_SECRET_KEY` (generated), `DJANGO_ALLOWED_HOSTS=.onrender.com`, `CORS_ALLOWED_ORIGINS` (the Vercel URL), `DJANGO_DEBUG=false`, `PYTHON_VERSION=3.12.13` |
| Vercel (frontend) | Root directory | `frontend` |
| | Framework | Vite (build `npm run build`, output `dist`) |
| | Environment | `VITE_API_URL` (the Render URL, no trailing slash) |

Render also adds its own hostname (`RENDER_EXTERNAL_HOSTNAME`) to `ALLOWED_HOSTS`. Django trusts Render's `X-Forwarded-Proto` header.

Steps:

1. **Render.** Either choose New > Blueprint and apply `render.yaml`, or create a web service with the settings above. Enter `TOMTOM_API_KEY` and a placeholder `CORS_ALLOWED_ORIGINS` (`https://example.com`), deploy, and check that `https://<service>.onrender.com/api/health` returns `{"status":"ok"}`.
2. **Vercel.** Choose Add New > Project and import this repository. Import only the `frontend` project (Vite), add `VITE_API_URL=https://<service>.onrender.com`, and deploy.
3. **Back to Render.** Set `CORS_ALLOWED_ORIGINS` to the Vercel production URL (`https://<project>.vercel.app`). Saving it redeploys the service.

Every push to `main` redeploys whichever service's folder changed.

## Tech stack

| Package | Used for |
| --- | --- |
| [Django](https://www.djangoproject.com/) 6.1 + [Django REST framework](https://www.django-rest-framework.org/) 3.18 | API, validation, caching |
| [django-cors-headers](https://github.com/adamchainz/django-cors-headers), [requests](https://requests.readthedocs.io/), [python-dotenv](https://github.com/theskumar/python-dotenv) | CORS, outside APIs, local settings |
| [gunicorn](https://gunicorn.org/) | Production server (1 worker, 4 threads) |
| [pytest](https://pytest.org/) | Backend tests |
| [Vitest](https://vitest.dev/) + [Testing Library](https://testing-library.com/) | Frontend tests |
| [React](https://react.dev/) 19 + [TypeScript](https://www.typescriptlang.org/) (strict) + [Vite](https://vite.dev/) 8 | Frontend app and build |
| [Material UI](https://mui.com/) 9 | Form, cards, slider, alerts |
| [MapLibre GL JS](https://maplibre.org/) 6 + [react-map-gl](https://visgl.github.io/react-map-gl/) 8 | Basemap and map controls |
| [deck.gl](https://deck.gl/) 9.4 | Route, checkpoint and label layers, and the GPU heatmap |
| [oxlint](https://oxc.rs/) | Frontend linting |
| [TomTom](https://developer.tomtom.com/), [Open-Meteo](https://open-meteo.com/), [OpenFreeMap](https://openfreemap.org/) | Truck routing and search, weather and time zones, basemap tiles |

## Known limitations

- **Rate limits.** TomTom and Open-Meteo free tiers limit requests per day, and Open-Meteo also per minute and per hour. A cold long-distance plan uses about 260 Open-Meteo locations, so two or three cold plans for new areas within one minute can hit the limit. The UI then asks the user to try again in a minute. Repeat and nearby plans mostly use the cache.
- **What the forecast is.** The weather is an hourly forecast at about 7-mile resolution, not a road-condition report. It does not include ice, visibility or road closures.
- **Heatmap resolution.** It is coarser than the checkpoints (0.6° between points for Denver to Salt Lake City, 1.2° for Chicago to Denver), so it shows regional patterns. The route colours give the per-checkpoint detail.
- **Generated alternatives** are only as good as the via points. On some trips TomTom returns fewer than three distinct routes.
- **The cache is per process.** Scaling to more than one worker or instance would need a shared cache such as Redis.
- **Free hosting.** Render's free plan sleeps after 15 idle minutes, and waking takes about a minute. A restart also empties the in-memory cache.

<p align="center">
  Built by Musab Chughtai for the Spotter AI assessment, 2026.
</p>
