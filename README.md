# Weather-Aware Truck Routing

Helps a truck driver pick the safest of three routes using forecast weather, load weight and travel time.

Enter an origin, a destination, a departure time and the load. The app then:

- asks TomTom for three truck routes;
- places weather checkpoints along each route (every 10, 25 or 50 miles);
- forecasts the weather at each checkpoint for the hour the truck will reach it;
- scores each checkpoint from Low to No Travel, using the brief's thresholds and load rules;
- ranks the routes and explains the recommendation in one sentence.

A 48-hour heatmap shows how the weather risk across the corridor changes after departure.

**Live app:** https://weather-aware-truck-routing-livid-two.vercel.app/ · API: https://weather-aware-truck-routing-7bqv.onrender.com/api/health

The API runs on Render's free plan, which sleeps after 15 idle minutes: the first request after a pause can take about a minute while it wakes up.

![Three Chicago to Denver routes with numbered labels, checkpoints and the 48-hour heatmap](docs/screenshots/4-heatmap.png)

| Hover a card: that route is highlighted, the others dim | Phone width |
| --- | --- |
| ![Route 2 highlighted](docs/screenshots/8-hover-highlight.png) | ![Phone layout](docs/screenshots/6-phone-map.png) |

More screenshots are in [docs/screenshots](docs/screenshots):
- [empty state](docs/screenshots/1-empty.png)
- [planning progress](docs/screenshots/2-progress.png)
- [ranked routes](docs/screenshots/3-routes.png)
- [checkpoint popup](docs/screenshots/5-checkpoint-popup.png)
- [phone form](docs/screenshots/7-phone-form.png)
- ["weather service busy" message](docs/screenshots/10-weather-busy.png)

## Contents

- [Using the app](#using-the-app)
- [Run locally](#run-locally)
- [Tests](#tests)
- [Architecture](#architecture)
- [API](#api)
- [External APIs](#external-apis)
- [Risk rules](#risk-rules)
- [Assumptions and decisions](#assumptions-and-decisions)
- [Performance](#performance)
- [Deployment](#deployment)
- [Known limits](#known-limits)

## Using the app

1. Type an origin and a destination (US places, with autocomplete), or click one of the two example trips under the form.
2. Departure is **local time at the origin**. The field's hint shows the zone, e.g. "Local time at the origin (MST)".
3. Load is the cargo weight in pounds (1 to 80,000).
4. Pick a weather interval: 10, 25 or 50 miles.

The results:

- **Route cards** are listed in rank order and each one shows:
  - distance and travel time;
  - arrival time;
  - a bar of miles at each risk level;
  - the average risk.

  The number badge on a card matches the label drawn on its line on the map. Hovering a card highlights that route and dims the others. Clicking a card zooms the map to that route; clicking it again shows all routes.
- **Route colours** show the weather at each checkpoint at the time the truck reaches it. Click a checkpoint to see its ETA, its forecast and the rule that set its level.
- **The heatmap** shows the conditions across the corridor at the hour picked on the slider (0 to 48 hours after departure). Drag the slider or press play.

All times are shown in the origin's time zone, with its abbreviation (e.g. "Sat, 10:00 am MST").

## Run locally

You need Python 3.12, Node 20.19+ (or 22.12+) and a TomTom API key (the free tier is enough). Open-Meteo needs no key.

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
npm run dev                     # http://localhost:5173; proxies /api to port 8000
```

`backend/.env` holds the secrets and is ignored by git. See [`backend/.env.example`](backend/.env.example) for every setting.

## Tests

```bash
cd backend && python -m pytest          # 892 tests, about 10 s, no network
cd frontend && npx tsc -b && npm run lint && npm run build
```

- `tests/risk/` covers the pure risk engine. It checks every band edge for wind, rain and snow, the load rules, segments, distance weighting, the ranking keys and their tie-breaks, and the nearest forecast hour. One test checks that the package imports nothing from Django or the network.
- `tests/api/` covers the clients, the planner and the views, with TomTom and Open-Meteo replaced by fakes; a fixture blocks real network access. It tests:
  - request parameters;
  - gross vehicle weight;
  - snowfall units, against a recorded response;
  - generated alternatives;
  - "no forecast" past the forecast's end;
  - plan caching;
  - validation errors;
  - time zones;
  - the 429 retry and the "busy" error.

## Architecture

```
backend/                       Django 6 + Django REST framework, no database
  config/settings.py           all settings from environment variables
  routing/
    risk/                      pure Python risk engine: no Django, no I/O
      conditions.py            bands, load rules, checkpoint level and its cause, 0-4 score
      route.py                 checkpoint miles, segments, miles per level, average risk
      ranking.py               ranking keys and the one-sentence reason
      forecast.py              nearest forecast hour, "no forecast" outside it
    clients/                   TomTom and Open-Meteo over one HTTP client (timeouts, call counts,
                               errors that never contain URLs, which carry the API key)
    geo.py                     distances, interpolation along a path, simplification
    planner.py                 one trip: routes -> checkpoints and ETAs -> weather -> risk -> ranking -> heatmap
    heatmap.py                 the corridor grid for the heatmap
    serializers.py / views.py  input validation, the four endpoints, the plan cache
  tests/

frontend/                      Vite + React 19 + TypeScript (strict), Material UI
  src/App.tsx                  page layout, request state, which route is hovered or selected
  src/components/              form (with examples), progress steps, route cards
  src/map/                     MapLibre map with a deck.gl overlay: route, checkpoint and label layers,
                               heatmap layer and its precomputed frames, slider, legend, popup
  src/api/                     typed API client
```

A plan request flows like this:

1. **Resolve places.** The browser sends the origin, destination, departure, load and interval to `POST /api/plan`. The backend resolves the places with TomTom Search, or uses the autocomplete coordinates directly. It looks up the origin's time zone. It then rounds the departure to 15 minutes and checks the 10-minute plan cache.
2. **Get routes.** One TomTom truck-routing call asks for up to 3 routes. If fewer come back, the planner requests more through via points.
3. **Place checkpoints.** Checkpoints are set every N miles along each route. Each ETA is interpolated from TomTom's per-instruction travel times.
4. **Fetch weather.** Checkpoints and heatmap grid points are rounded to 0.1° and deduplicated. Weather for them is fetched from Open-Meteo in batches of 100 (4 requests in parallel), and each point is cached for the hour.
5. **Score and rank.** The pure risk engine scores the checkpoints and segments, then ranks the routes.
6. **Build the heatmap.** For each of the 49 hours (0 to 48) the grid gets a risk score. The browser turns all 49 frames into typed arrays once, so the slider only switches between frames already in memory.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness check (used by Render) |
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

- A `departure` without a UTC offset is local time at the origin. One with an offset (e.g. `2026-12-19T13:00:00Z`) is used as given.
- In the response, every time is in the origin's zone. The `request` block contains `timezone` (e.g. `America/Chicago`) and `timezone_abbreviation` (e.g. `CST`).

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

## External APIs

- **TomTom Routing v1 `calculateRoute`** with:
  - `travelMode=truck`, `vehicleCommercial=true`
  - `vehicleWeight` (gross, kg)
  - `maxAlternatives=2`, `departAt` (UTC), `routeType=fastest`, `traffic=true`
  - `report=effectiveSettings`, `instructionsType=coded`

  Each route includes TomTom's effective settings, as proof that truck mode and the weight were applied.
- **TomTom Search** (fuzzy search) with `typeahead=true` and `countrySet=US`, for the autocomplete and for free-text places.
- **Open-Meteo Forecast**, which needs no key:
  - Hourly `wind_speed_10m`, `rain`, `showers` and `snowfall`, with `wind_speed_unit=mph`, `precipitation_unit=inch` and `forecast_days=7`. Each request covers many locations.
  - With `precipitation_unit=inch`, `snowfall` is snow depth in inches (Open-Meteo's centimetres divided by 2.54), not water equivalent. This was checked against the live API: an hour with 4.76 cm (1.874 in) of snow had a water equivalent of 6.8 mm. A test on a recorded response pins it.
  - `timezone=auto`, for one point, gives the origin's IANA time zone. This result is cached for 30 days.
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

From the specification:

- **Shared boundaries.** A value on a boundary shared by two classes takes the higher class. For example, 25 mph wind is Moderate.
- **Checkpoints.** They are placed every 10, 25 or 50 miles (default 25), plus at the origin and the destination. Each segment between two checkpoints takes the worse endpoint's level.
- **ETA and forecast hour.** A checkpoint's ETA is the departure plus the route's cumulative travel time at that point. Its weather comes from the forecast hour nearest the ETA. An ETA outside the forecast is marked "no forecast", never guessed.
- **Generated alternatives.** If TomTom returns fewer than 3 routes, the missing ones are requested through via points and marked "generated alternative".
- **Weather points.** They are rounded to 0.1° (about 7 miles) and deduplicated. Each point's forecast is cached for the current UTC hour, and geocodes for 24 hours.
- **Input limits.** Load is 1 to 80,000 lb. The departure must be within the next 48 hours.

Decisions the specification does not cover:

1. **Open upper bounds stay in the lower class.** Rain of exactly 1.00 in/hr and snow of exactly 3.0 in/hr are Severe, because the brief defines No Travel as "> 1.00" and "> 3.0". These edges are not shared.
2. **No-forecast checkpoints never hide a known hazard.** A segment with one forecast endpoint takes that endpoint's level. Only a segment with no forecast at either end counts as no-forecast miles. Those miles are left out of the average risk, and the ranking does not penalize them.
3. **Average risk is compared at 3 decimals** in the ranking, so floating-point noise cannot decide a tie. Miles are compared at 0.1 mile, as specified.
4. **Ties.**
   - When two conditions share the worst level, the reported cause is wind, then rain, then snow.
   - Routes that are equal on every ranking key keep TomTom's order.
   - A route with no known average risk sorts after a route with one.
5. **An ETA exactly halfway between two forecast hours uses the later hour.** "Outside the forecast" means more than 30 minutes before the first hour or after the last.
6. **The cache is in memory (`LocMemCache`).** The backend therefore runs one gunicorn worker with 4 threads, so every request shares one cache, and threads still serve requests concurrently while they wait on outside APIs. The cache is lost on restart.
7. **No database, auth or admin.** The API is stateless. `DJANGO_SECRET_KEY` is required unless `DJANGO_DEBUG=true`.
8. **Rain is Open-Meteo's `rain` + `showers`, not `precipitation`.** Open-Meteo's `precipitation` includes the water equivalent of snowfall, so using it would count snow twice.
9. **TomTom gets the gross vehicle weight; the risk rules get the load.** `vehicleWeight` is the load plus 35,000 lb (a typical empty tractor-trailer), capped at 80,000 lb (the US federal gross limit) and converted to kg. The load rules (over 30,000 lb, over 40,000 lb) use the load alone.
10. **ETAs along the route** are interpolated linearly between TomTom's guidance instructions, which give the travel time to each instruction point. Mile markers are scaled to match TomTom's reported route length.
11. **Departures up to 15 minutes in the past are accepted**, because a "now" departure ages while the form is being filled in. TomTom rejects a past `departAt`, so the backend sends the later of the departure and now + 1 minute.
12. **Origin and destination** may be free text (the best TomTom match is used) or `{lat, lon, label}` from the autocomplete.
13. **Generated alternatives.**
    - **Via points.** They sit perpendicular to the main route at its midpoint. The first two are offset 15% of the straight-line distance, left then right; the next two, 30%.
    - **Duplicates.** A result that matches an existing route is discarded. A match means length and time within 1%, and positions within 2 km at 25%, 50% and 75% of the way.
    - **Too few routes.** If TomTom cannot route through any via point, fewer than 3 routes are returned.
14. **Heatmap grid.**
    - **Hours.** Hour 0 is the departure rounded to the hour in the origin's zone, and frames run to hour 48.
    - **Spacing.** The grid covers the routes' corridor, keeping points within 1.5 cells of a route. The spacing is a multiple of 0.1° so the points share the weather cache. It starts at about 20 cells along the longer side and widens by 0.1° until the grid has **at most 120 points**.
    - **Scores.** Each point gets a continuous score from 0 to 4 whose whole part is the risk level, load rules included, so the heatmap colours match the legend.
15. **Weather budget per plan.** Open-Meteo counts every location in a request against its limits (600 per minute, plus hourly and daily caps on the free plan). Checkpoints keep their 0.1° accuracy, and the heatmap gets the 120-point budget. Measured cold plans:

    | Trip (25-mile interval) | Checkpoint points | Heatmap points | Total locations | Open-Meteo requests |
    | --- | --- | --- | --- | --- |
    | Chicago to Denver (3 routes, ~1,000-1,340 mi) | 141 | 115 | 256 + 1 time-zone lookup | 4 |
    | Denver to Salt Lake City (3 routes, ~490-620 mi) | 64 | 99 | 161 + 1 time-zone lookup | 3 |

    Before the budget, Chicago to Denver used 425 locations. Keeping 0.1° checkpoints every 25 miles on three 1,000-mile routes alone needs about 140 points, so long trips cannot get down to 150 in total without coarser checkpoints. A 50-mile interval roughly halves the checkpoint count.
16. **Open-Meteo 429.** A rate-limited request is retried once after 2 seconds. If it is refused again, `/api/plan` returns 503 with `code: "weather_busy"`, and the UI shows "Weather service is busy, try again in a minute."
17. **Route geometry** is simplified to about 50 m, and each segment refers to an index range of it. This keeps the response small: about 250 KB for Chicago to Denver, with three routes and 49 heatmap frames.
18. **Whole plans are cached for 10 minutes.**
    - **The key.** It is made of the origin, destination, departure, load and interval.
    - **Departure rounding.** The departure is rounded to the nearest 15 minutes before planning, so a cached plan is exactly the plan for the departure it reports.
    - **Different departures** still share the per-point weather cache, but each one makes its own TomTom routing call, because traffic-aware travel times depend on the departure.
19. **Time zones.**
    - **Which zone.** All times use the origin's time zone. Open-Meteo provides the zone (`timezone=auto`), and the abbreviation comes from the IANA database (Open-Meteo itself only gives "GMT-7").
    - **The departure field.** Its input is read in that zone. When the origin changes, the default departure (the next quarter hour) is recomputed in the new zone. A departure typed by the user is kept as wall-clock time.
    - **Across zones.** A trip that crosses zones (Chicago to Denver) shows its arrival in the origin's zone, so all the times on the page can be compared directly.
20. **Progress steps follow typical timings.** `/api/plan` is one request, so the steps (finding routes, getting weather, scoring) advance at about 4.5 s and 7.5 s, which matches where the measured time goes. The last step waits for the response.
21. **Heatmap colours are risk levels.** The heatmap averages the scores of nearby points and maps 0 to 5 onto five bands, so a colour means the level of its score. Low is a faint tint, so calm weather still shows the corridor without hiding the map.
22. **Heatmap smoothing.** The blend radius is 3.5 grid cells at every zoom, which hides the cell edges. The weights texture is 512 px; deck.gl's default is 2048 px. Every new frame re-renders this texture:
    - at 2048 px, dragging the slider ran at 33 fps on an Intel UHD 630;
    - at 1024 px it still dropped some frames;
    - at 512 px with the wider radius it holds 60 fps (see [Performance](#performance)).
23. **Route identity.** Each route gets a number badge (1, 2, 3) on its line, matching its card. Labels sit at different fractions of each route (50%, 33%, 67%) so they don't overlap where routes share a road. Highlighting works this way:
    - **Hover and select.** Hovering a card dims the other routes (only a layer opacity changes) and redraws the hovered route on top. A selected card stays highlighted when the pointer leaves.
    - **The heatmap is untouched.** None of this rebuilds the heatmap.
24. **Basemap.** OpenFreeMap's Positron style is free and needs no key. Vite bundles MapLibre 6's worker, which is registered with `setWorkerUrl`; otherwise MapLibre looks for a worker file that the bundler does not emit.
25. **Code splitting.** The map (MapLibre and deck.gl) is loaded lazily in its own chunk, so the form appears before the map is ready:
    - initial JavaScript: 173 KB gzipped;
    - map chunk: 538 KB gzipped.
26. **Deploy security checks.** `manage.py check --deploy` warns about CSRF, X-Frame-Options, HSTS and SSL redirect. The API is JSON-only, with no cookies, sessions or HTML pages, so CSRF and framing do not apply. Render serves HTTPS only and redirects HTTP itself.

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

The example buttons send coordinates, so they skip the two search calls.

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

1. **Render.** Choose New > Blueprint, connect this GitHub repository and apply `render.yaml`.
   - When asked, enter `TOMTOM_API_KEY`.
   - For `CORS_ALLOWED_ORIGINS`, enter a placeholder (`https://example.com`) for now.
   - Wait for the deploy, then open `https://<service>.onrender.com/api/health`, which should return `{"status":"ok"}`.
2. **Vercel.** Choose Add New > Project, import this repository and set the Root Directory to `frontend`.
   - Add the environment variable `VITE_API_URL=https://<service>.onrender.com`.
   - Deploy.
3. **Back to Render.** Set `CORS_ALLOWED_ORIGINS` to the Vercel production URL (`https://<project>.vercel.app`). Saving it redeploys the service.

Render's free plan sleeps after 15 minutes without traffic, so the first request after a pause takes about a minute while it wakes up. A restart also empties the in-memory cache.

## Known limits

- **Rate limits.** TomTom and Open-Meteo free tiers limit requests per day, and Open-Meteo also per minute and per hour. A cold long-distance plan uses about 260 Open-Meteo locations, so two or three cold plans for new areas within one minute can hit the limit. The UI then asks the user to try again in a minute. Repeat and nearby plans mostly use the cache.
- **What the forecast is.** The weather is an hourly forecast at about 7-mile resolution, not a road-condition report. It does not include ice, visibility or road closures.
- **Heatmap resolution.** It is coarser than the checkpoints (0.6° between points for Denver to Salt Lake City, 1.2° for Chicago to Denver), so it shows regional patterns. The route colours give the per-checkpoint detail.
- **Generated alternatives** are only as good as the via points. On some trips TomTom returns fewer than three distinct routes.
- **The cache is per process.** Scaling to more than one worker or instance would need a shared cache such as Redis.
- **Free Render instance.** Cold starts are slow (see [Deployment](#deployment)). The page calls `/api/health` as soon as it opens, which starts waking the server before the user plans a trip. If the server hasn't answered within 2.5 s, the page shows "Waking up the server…" until it does ([screenshot](docs/screenshots/11-waking-server.png)).
