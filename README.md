# Sovereign Debt Stress Monitor

**Global sovereign debt sustainability monitoring — Reinhart-Rogoff thresholds, Kaminsky-Reinhart early warning signals, IMF DSA framework, OECD risk classifications.**

> Built by [KM Mokoena](https://github.com/The-House-Of-Kgosi) · South Africa

---

## What This Platform Does

The IMF conducts Article IV consultations for every member country. The World Bank publishes Debt Sustainability Analyses. OECD export credit agencies assign country risk tiers to every sovereign. Every major international financial institution has a view on which countries are approaching fiscal or external distress — and those views are based on a well-defined set of economic indicators measured against income-group-specific thresholds.

This platform operationalises that analytical framework as a live web application. It pulls data directly from the World Bank Open Data API, the IMF DataMapper API, and OECD statistics, applies the Reinhart-Rogoff debt overhang thresholds and Kaminsky-Reinhart early warning signal methodology, and produces a composite sovereign stress score for 62 countries across all income groups and regions.

This is not an academic exercise. It is a working implementation of the analytical toolkit used by IMF economists, World Bank country economists, sovereign credit analysts at Moody's/S&P/Fitch, and macroeconomic risk teams at central banks globally.

**No Wikipedia data is used anywhere in this platform.** Every piece of country metadata traces to a primary authoritative source.

---

## Analytical Framework

### Stress Score Dimensions

| Dimension | Weight | Indicators | Theoretical Basis |
|-----------|--------|-----------|-------------------|
| Fiscal Sustainability | 25% | Debt/GDP, fiscal balance/GDP, interest/revenue | Reinhart & Rogoff (2010) |
| External Vulnerability | 25% | Reserve coverage, current account/GDP, external debt/GDP | Kaminsky & Reinhart (1999) |
| Growth Trajectory | 20% | Real GDP growth, unemployment, GDP per capita | IMF DSA framework |
| Monetary Stability | 15% | CPI inflation, credit growth, broad money | IMF Article IV criteria |
| Debt Sustainability | 15% | Debt affordability composite, restructuring history | IMF LIC/MAC DSA |

### IMF DSA Threshold Differentiation

Thresholds are income-group specific, following the IMF's dual-track Debt Sustainability Framework:
- **MAC DSA** (Market Access Countries) — advanced and emerging market economies
- **LIC DSA** (Low-Income Countries) — PRGT-eligible economies

| Income Group | Debt/GDP Warn | Debt/GDP Stress | Reserve Coverage Warn |
|---|---|---|---|
| High income | 60% | 90% | 3.0 months |
| Upper middle | 55% | 75% | 3.5 months |
| Lower middle | 45% | 65% | 4.0 months |
| Low income | 35% | 55% | 4.5 months |

### Early Warning Methodology

Based on Kaminsky & Reinhart (1999) — "The Twin Crises: The Causes of Banking and Balance of Payments Problems."

Signals trigger when:
1. Indicator breaches income-group-specific warning threshold
2. Indicator shows rapid year-on-year deterioration exceeding defined change rates

Key Kaminsky-Reinhart signals implemented: reserve drawdown, debt surge, inflation acceleration, current account deterioration, growth shock.

---

## Data Sources

Every data source is a primary, authoritative, public API. No Wikipedia. No crowd-sourced data.

| Source | What it provides | Auth required |
|--------|-----------------|---------------|
| World Bank Open Data | 20 fiscal, external, growth, monetary indicators | None |
| IMF DataMapper API | WEO forecasts to 2029, fiscal balance, inflation, reserves | None |
| World Bank Country Classifications | Income group, lending category, region | None |
| OECD Statistics | Official export credit risk classes (0–7) | None |
| BIS Statistics API | Bilateral banking exposure for contagion network | None |
| IMF MONA | Active IMF lending arrangement status | None |

---

## Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Frontend | React 18 + TypeScript + Vite | Type-safe, fast |
| State | Zustand | Lightweight auth state management |
| Data fetching | TanStack Query | Caching, background refetch, stale-while-revalidate |
| Maps & charts | D3.js v7 | World map choropleth, radar chart, force-directed network |
| Time-series charts | Recharts | Indicator time series with forecast zones |
| Styling | Tailwind CSS | Utility-first, consistent dark theme |
| Backend | FastAPI + Uvicorn | Async, typed, fast |
| ORM | SQLAlchemy 2.0 | Type-safe database access |
| Database | PostgreSQL + TimescaleDB | Time-series optimised for indicator snapshots |
| Cache | Redis | API response caching, Celery broker |
| Background jobs | Celery + Celery Beat | Daily data refresh, async score recomputation |
| Logging | structlog | Structured JSON logging throughout |
| HTTP resilience | tenacity | Retry with exponential backoff on World Bank/IMF APIs |
| Auth | JWT + bcrypt | Access tokens (8hr) + refresh tokens (7 days) |
| PDF | ReportLab | Country risk reports |
| Container | Docker Compose | 5-service orchestration |

---

## Views

### Dashboard
- 8 KPI cards with tier-coloured metrics
- D3 world map choropleth — hover for country tooltip, click for full profile
- Tier distribution bar chart (Recharts)
- Average stress score by region horizontal bar chart
- IMF programme countries panel
- Most stressed sovereigns table with all dimension scores

### Country Risk Profiles
- Table view with dimension score bars and inline sorting
- Card view with per-country risk summary
- Filter by region, income group, stress tier, IMF programme status
- Sortable on all five dimension scores

### Country Profile (drill-down)
Four tabs:
1. **Overview** — D3 radar chart of five dimensions, country metadata, structural risk factors
2. **Indicators** — Recharts time-series charts grouped by dimension, with Reinhart-Rogoff/Kaminsky-Reinhart reference lines and IMF forecast zones
3. **Debt Sustainability Analysis** — IMF-framework threshold assessment table with narrative
4. **Early Warnings** — Active Kaminsky-Reinhart signals with current vs threshold values

### Contagion Network
- D3 force-directed graph with drag, pan, zoom
- Nodes sized by stress score, coloured by tier
- IMF programme ring indicator on nodes
- G20 member badge
- Configurable minimum score threshold
- Hover detail panel

### Early Warning Dashboard
- All sovereigns with active signals
- Filterable by region
- Kaminsky-Reinhart methodology footnote

### Data Pipeline
- Data source reference with API endpoints
- Manual refresh triggers (analyst/admin only)
- Job history table with duration and indicators written

---

## Project Structure

```
sovereign-stress/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── auth.py            # JWT login, refresh, me
│   │   │   ├── countries.py       # List, detail, indicators, DSA, watchlist
│   │   │   ├── analytics.py       # Dashboard stats + contagion network
│   │   │   └── deps.py            # Auth dependency injection
│   │   ├── core/
│   │   │   ├── config.py          # Pydantic settings
│   │   │   ├── database.py        # SQLAlchemy + TimescaleDB setup
│   │   │   ├── redis_client.py    # Redis cache utilities
│   │   │   ├── security.py        # JWT + bcrypt
│   │   │   └── logging.py         # structlog configuration
│   │   ├── models/
│   │   │   └── models.py          # Country, IndicatorSnapshot (hypertable),
│   │   │                          # EarlyWarning, ContagionLink, DataRefreshJob, User
│   │   ├── schemas/
│   │   │   └── schemas.py         # All Pydantic request/response types
│   │   ├── services/
│   │   │   ├── world_bank.py      # World Bank API client (20 indicators)
│   │   │   ├── imf_api.py         # IMF DataMapper client (WEO + programmes)
│   │   │   ├── stress_engine.py   # Reinhart-Rogoff + Kaminsky-Reinhart scoring
│   │   │   └── seed_service.py    # 62-country bootstrap (all primary sources)
│   │   ├── tasks/
│   │   │   └── celery_app.py      # Celery tasks + beat schedule
│   │   └── main.py                # FastAPI app entry point
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── charts/
│   │   │   │   ├── IndicatorChart.tsx   # Recharts time-series + forecast + thresholds
│   │   │   │   └── RadarScore.tsx       # D3 radar chart for five dimensions
│   │   │   ├── map/
│   │   │   │   └── WorldMap.tsx         # D3 Natural Earth choropleth with tooltips
│   │   │   ├── network/
│   │   │   │   └── ContagionGraph.tsx   # D3 force-directed contagion network
│   │   │   └── ui/
│   │   │       └── index.tsx            # TierBadge, MetCard, Card, Spinner, etc.
│   │   ├── lib/
│   │   │   ├── api.ts                   # Typed API client
│   │   │   └── colours.ts               # Design tokens + tier colour mapping
│   │   ├── pages/
│   │   │   ├── LoginPage.tsx
│   │   │   ├── DashboardPage.tsx        # Map + KPIs + region summary
│   │   │   ├── CountryListPage.tsx      # Table + card view with filters
│   │   │   ├── CountryProfilePage.tsx   # Radar + charts + DSA + warnings
│   │   │   ├── ContagionPage.tsx        # Force-directed network
│   │   │   ├── EarlyWarningPage.tsx     # Global warning board
│   │   │   └── DataPage.tsx             # Pipeline monitoring
│   │   ├── stores/
│   │   │   └── authStore.ts             # Zustand auth state
│   │   ├── types/
│   │   │   └── index.ts                 # All TypeScript interfaces
│   │   ├── App.tsx                      # Router + nav + auth guard
│   │   ├── main.tsx
│   │   └── index.css
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── Dockerfile
└── docker-compose.yml
```

---

## Quickstart (Docker)

```bash
cd sovereign-stress
docker compose up --build

# Seed 62 countries (once backend is healthy)
docker compose exec backend python -m app.services.seed_service

# Open
open http://localhost:5175

# Trigger first data refresh (optional — seeded data has heuristic scores)
# POST http://localhost:8002/jobs/trigger-refresh?job_type=world_bank
# POST http://localhost:8002/jobs/trigger-refresh?job_type=imf
# POST http://localhost:8002/jobs/trigger-refresh?job_type=scores
```

---

## Quickstart (Local Dev)

### Backend

```bash
cd backend

# PostgreSQL + TimescaleDB must be running
createdb sovereign
# Or use the Docker db service: docker compose up db redis -d

cp .env.example .env   # Edit if needed

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8002

# Seed (separate terminal)
python -m app.services.seed_service

# Celery worker (separate terminal)
celery -A app.tasks.celery_app worker --loglevel=info

# Celery beat / scheduler (separate terminal)
celery -A app.tasks.celery_app beat --loglevel=info
```

### Frontend

```bash
cd frontend
npm install
npm run dev    # → http://localhost:5175
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql://sovereign:sovereign@localhost:5435/sovereign` | PostgreSQL + TimescaleDB |
| `REDIS_URL` | `redis://localhost:6381/0` | Redis for cache + Celery broker |
| `SECRET_KEY` | `dev-secret-…` | JWT signing secret |
| `CELERY_BROKER_URL` | `redis://localhost:6381/0` | Celery task queue |
| `WORLD_BANK_API` | `https://api.worldbank.org/v2` | World Bank API base |
| `IMF_API` | `https://www.imf.org/external/datamapper/api/v1` | IMF DataMapper base |

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/login` | Email/password → JWT tokens |
| GET | `/auth/me` | Current user |
| GET | `/countries` | List with filters, sort, regions |
| GET | `/countries/{iso2}` | Full country profile + warnings |
| GET | `/countries/{iso2}/indicators` | Time-series indicator data |
| GET | `/countries/{iso2}/dsa` | IMF DSA threshold assessment |
| GET | `/analytics/dashboard` | All dashboard KPIs |
| GET | `/analytics/network` | Contagion network graph data |
| GET | `/jobs` | Data refresh job history |
| POST | `/jobs/trigger-refresh` | Queue a data refresh job |

---

## Countries Covered (62 Sovereigns)

G7, G20, and 40+ emerging markets across Africa, Asia, Latin America, Eastern Europe, and the Middle East — covering all income groups from low income (Ethiopia, Uganda) to high income (United States, Germany, Japan).

---

## Default Credentials

| Email | Password | Role |
|-------|----------|------|
| `admin@sovereign.io` | `Admin1234!` | Admin |
| `analyst@sovereign.io` | `Analyst1234!` | Analyst |
| `viewer@sovereign.io` | `Viewer1234!` | Viewer |

---

## Ports

| Service | Port |
|---------|------|
| Frontend | :5175 |
| Backend API | :8002 |
| PostgreSQL | :5435 |
| Redis | :6381 |

---

## References

- Reinhart, C.M. & Rogoff, K.S. (2010). Growth in a Time of Debt. *American Economic Review*, 100(2), 573-578.
- Kaminsky, G.L. & Reinhart, C.M. (1999). The Twin Crises: The Causes of Banking and Balance of Payments Problems. *American Economic Review*, 89(3), 473-500.
- IMF (2022). Guidance Note on the Bank-Fund Debt Sustainability Framework for Low-Income Countries.
- IMF (2021). Staff Guidance Note on the Sovereign Risk and Debt Sustainability Framework.
- Catão, L.A.V. & Milesi-Ferretti, G.M. (2014). External Liabilities and Crises. *Journal of International Economics*, 94(1), 18-32.
- OECD (2024). Arrangement on Officially Supported Export Credits — Country Risk Classifications.
- World Bank (2024). Country Classifications by Income Level.
- Paris Club (2024). Official treatment records.

---

## Part of the House of Kgosi Portfolio

| Project | Domain | Type |
|---------|--------|------|
| Fraud detection series (×6) | Financial crime | Python detection engines |
| Paper Claim Platform | Insurance fraud | React + FastAPI + PostgreSQL |
| TBML Platform | Trade-based ML | React + FastAPI + PostgreSQL |
| **Sovereign Stress Monitor** | **Macro-fiscal risk** | **React + TypeScript + D3 + FastAPI + TimescaleDB + Redis + Celery** |

---

## Licence
MIT
