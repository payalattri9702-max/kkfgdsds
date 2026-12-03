[![CI](https://github.com/payalattri9702-max/kkfgdsds/actions/workflows/ci.yml/badge.svg)](https://github.com/payalattri9702-max/kkfgdsds/actions/workflows/ci.yml)

# UK Wind Forecast Monitor

This app shows a UK day-ahead power buyer what national wind generation the market forecast said, compared with what actually generated, for decisions taken in January 2026. You pick the auction gate (or a minimum lead time), see the forecast you could have bought against, and read the error as shortfall and surplus risk rather than a single average.

## Live demo

- Dashboard: https://kkfgdsds-hazel.vercel.app
- API docs: https://kkfgdsds-hazel.vercel.app/api/docs
- Health: https://kkfgdsds-hazel.vercel.app/api/health
- Video walkthrough: https://youtu.be/7XFXJWRSxZI

## Key findings for January 2026 (09:20 gate)

Figures are from `python analysis/check_core.py` on the stored January files (744 matched hours, coverage 1.0).

- MAE is 2,022.5 MW, which is 17.9% of mean actual generation (nMAE).
- Bias is +1,745.9 MW: the forecast was high on average.
- Shortfall risk (P90 of signed error) is 4,150 MW and surplus risk (P10) is 430 MW. In 8 of 10 hours, actual wind was between 430 MW above and 4,150 MW below the forecast.
- Waiting until the 09:50 gate only lowers MAE from 2,022.5 MW to 1,995.6 MW (26.9 MW).

## How it works

A delivery day is the Europe/London calendar date of the settlement period. The decision-time rule keeps, for each target hour, the latest forecast whose publish time is at or before the gate clock time in UK local time on the day before that delivery day. Fixed-horizon mode instead keeps the latest forecast whose lead time is at least the chosen number of hours.

Error is forecast minus actual, so a positive error means the forecast was too high and a buyer would be short of wind. Hourly forecasts are joined only to actuals that fall on the hour; the half-hourly actuals stay on the chart but are not in the error statistics. MAPE is not used because an hour with very low generation makes a percentage of that hour unstable. nMAE divides MAE by the mean actual instead. The cover figures are asymmetric: shortfall risk is the P90 of the signed error (how far wind falls below the forecast), and surplus risk is the P10 (how far it rises above), each floored at zero and rounded to the nearest 10 MW.

## Assumptions and scope

Buying decisions in January 2026 are scored on delivery from 2 January 2026 through 1 February 2026. The series is GB national wind only, from the Elexon BMRS FUELHH stream with `fuelType=WIND` and the WINDFOR stream. Delivery days follow the UK calendar, including BST when the window reaches it. Gate presets are 09:20 (EPEX 60-minute auction) and 09:50 (N2EX day-ahead auction).

## Architecture

```
Elexon BMRS API
  -> scripts/fetch_data.py
  -> backend/data/*.csv
  -> FastAPI
       loader -> core/selection -> core/metrics -> services -> routes
  -> React dashboard
```

Locally, Docker Compose runs nginx for the dashboard and uvicorn for the API. The browser talks only to nginx, which proxies `/api/` to the backend. In production, one Vercel project runs two services from `vercel.json`: the Vite app and FastAPI. Rewrites send `/api/*` to the API service with the original path, and every other path to the web service. Interactive docs are at `/api/docs` so they travel with that rewrite.

## Repository structure

```
.
├── .github/workflows/ci.yml    GitHub Actions: ruff, pytest, frontend lint and build
├── analysis/
│   ├── check_core.py           Prints selection and metric summaries for the stored month
│   ├── explore.py              Writes the exploration report from the CSVs
│   └── exploration_report.md   Row counts, ranges, and publish-time profile
├── backend/
│   ├── app/main.py             FastAPI app, CORS, docs under /api
│   ├── app/api/                Routes and query validation
│   ├── app/core/               Forecast selection and error metrics
│   ├── app/data/loader.py      CSV loading; DATA_DIR overrides backend/data
│   ├── app/services/           Turns core results into API models
│   ├── app/models.py           Response models
│   ├── data/                   actuals.csv, forecasts.csv, metadata.json
│   ├── tests/                  pytest suite
│   ├── requirements.txt        Runtime dependencies
│   ├── requirements-dev.txt    pytest and ruff
│   └── Dockerfile              API image; context is the repo root
├── frontend/
│   ├── src/                    React dashboard, API client, charts
│   ├── nginx.conf              SPA fallback and /api proxy
│   ├── Dockerfile              Multi-stage Node build and nginx
│   └── package.json            Vite, React, Tailwind, Recharts
├── scripts/fetch_data.py       Downloads and cleans Elexon actuals and forecasts
├── docker-compose.yml          Local nginx + API
├── vercel.json                 Vercel web and API services
├── pyproject.toml              Ruff and pytest configuration
├── .env.example                Optional environment variables
└── README.md                   This document
```

The data profile is written up in [analysis/exploration_report.md](analysis/exploration_report.md).

## How to run

### Docker

```bash
docker compose up --build
```

Dashboard: http://localhost:8080. API docs: http://localhost:8000/api/docs.

### Without Docker

```bash
python -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --app-dir backend
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:5173 (Vite proxies `/api` to port 8000).

### Refresh data

```bash
.venv/bin/python scripts/fetch_data.py
```

### Checks

```bash
.venv/bin/ruff check .
.venv/bin/pytest
cd frontend && npm run lint && npm run build
```

## API endpoints

| Path | Parameters | Returns |
| --- | --- | --- |
| `GET /api/health` | none | `{ "status": "ok" }` |
| `GET /api/meta` | none | Available delivery days, gate presets, defaults, horizon limits, fetch provenance |
| `GET /api/series` | `start`, `end` (YYYY-MM-DD), `mode` (`gate` or `horizon`), `gate` (HH:MM), `horizon_h` | Selected hourly forecasts with actual and error, half-hourly actuals, coverage, publishes used |
| `GET /api/metrics` | same as `/api/series` | Summary (MAE, bias, nMAE, quantiles), cover risks, by hour, by day, error histogram |
| `GET /api/error-by-horizon` | `start`, `end` | Six lead-time buckets over every stored forecast in the window, not only the selected publish |
| `GET /api/docs` | none | Swagger UI |
| `GET /api/openapi.json` | none | OpenAPI schema |

Omitted dates default to the full stored range. `mode` defaults to `gate`, `gate` to `09:20`, and `horizon_h` to `24` (allowed 0–72).

## Testing

`pytest` collects 33 tests.

- Selection: inclusive cutoff, a publish one minute later excluded, latest qualifying publish wins, a missing hour drops out of the join while coverage still uses 24 hours per delivery day, a BST delivery day and cutoff, an inclusive 24-hour minimum horizon, inclusive dates, and rejected gate strings.
- Metrics: a hand-calculated summary, empty frames, horizon bucket edges, histogram counts, and asymmetric cover on a skewed error sample.
- Loader: UTC timestamps from `DATA_DIR`, and a clear error when a column is missing.
- Parsing: non-wind rows dropped, forecasts at or before publish time dropped, duplicates keep the last row, rows outside the target window dropped, timestamps stored as UTC.
- API: health, meta, gate cutoff, horizon mode, numeric metrics, horizon bucket order, 422 validation, and a real-data check that 15 January 2026 uses the 07:30 publish at gate 09:20 and the 09:30 publish at gate 09:50.

## Use of AI tools

AI tools were used. Claude was used for planning, domain research, design, and code review. Cursor was used for code generation. I reviewed, tested, and verified the logic and the numbers.

## Limitations and next steps

The positive bias is unconfirmed. It may come from curtailment, or from the scope of these two datasets. The monitor covers only January 2026, and nothing refreshes the CSVs on a schedule. Useful next steps are a bias-corrected forecast evaluated out of sample, the same view for solar and demand, and alerts when the error leaves the usual band.
