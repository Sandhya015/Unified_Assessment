# Electric Vehicle Analytics (Take-Home)

Python **3.11+** pipeline + **FastAPI** + **MongoDB** for Washington State EV population data (~270K rows).

## What’s in the repo

| Piece | Role |
|--------|------|
| `app/pipeline/` | Read CSV or Excel (local or `s3://`), validate, transform, bulk **upsert** into MongoDB, create indexes |
| `app/routers/vehicles.py` | REST endpoints using aggregation pipelines tuned to those indexes |
| `tests/` | Integration-style tests with **mongomock** (no Mongo required for `pytest`) |

## Prerequisites

- Python 3.11+ (3.12 works)
- MongoDB reachable at `MONGODB_URI` when you run the pipeline or the API against a real DB

## Setup

```bash
cd /home/sandhyam/Unified_Assessment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env: set EV_DATA_PATH to your file (CSV or .xlsx) and Mongo URI
```

### Your data file

The assignment mentions CSV; this project also accepts **Excel** (your file: `Electric_Vehicle_Population_Data (1).xlsx`). Set:

```env
EV_DATA_PATH=/home/sandhyam/Unified_Assessment/Electric_Vehicle_Population_Data (1).xlsx
```

## Phase 1 — Load data into MongoDB

```bash
source .venv/bin/activate
export PYTHONPATH=.
python -m app.pipeline
# Or override path once:
python -m app.pipeline "/path/to/Electric_Vehicle_Population_Data.csv"
```

**S3:** set `EV_DATA_PATH=s3://bucket/key.csv` (or `.xlsx`) and configure AWS credentials in the environment; `boto3` is in `requirements.txt`.

## Phase 2 — Run the API

```bash
source .venv/bin/activate
export PYTHONPATH=.
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- OpenAPI UI: `http://localhost:8000/docs`
- Health: `GET /health`

### Endpoints

- `GET /api/v1/vehicles/summary`
- `GET /api/v1/vehicles/county/{county_name}` — query: `page`, `page_size`, `model_year`, `sort_by`, `sort_order`
- `GET /api/v1/vehicles/make/{make}/models`
- `POST /api/v1/vehicles/analyze` — JSON body with `filters` and `group_by`
- `GET /api/v1/vehicles/trends`

## Tests

```bash
PYTHONPATH=. pytest tests/ -v
```

## Design decisions (good to mention in interviews)

1. **Stable schema** — Original CSV headers are renamed to **snake_case** so API and queries stay consistent and easy to index.
2. **Upserts on `dol_vehicle_id`** — In this dataset the ID is unique; re-running the pipeline **updates** existing rows instead of duplicating them (idempotent loads).
3. **Indexes** — Compound and single-field indexes match Phase 2 access patterns: county + optional `model_year`, `make` + `model`, `model_year` for trends, `electric_range` for minimum-range filters, etc. Indexes are created **after** the bulk write to speed the first large load.
4. **Validation** — Rows missing required dimensions (county, make, model, year, type, DOL id) or with impossible year/range are **dropped** with **logged** sample errors (fail-fast on “zero valid rows”).
5. **BEV / PHEV / CAFV** — Derived in aggregation with **case-insensitive** `$regexMatch`, and CAFV checks **“not eligible” before “eligible”** so strings like “Not eligible …” are not misclassified.
6. **`POST /analyze`** — Two aggregations (group stats + “top make/model per group”) merged in Python for clarity and correct **totals vs. modal** vehicle.
7. **Tests** — `mongomock` gives fast, deterministic checks of each endpoint without a live MongoDB.

## Environment variables

See `.env.example` for `MONGODB_URI`, `MONGODB_DB_NAME`, `EV_DATA_PATH`.

## Submission checklist

- Grant repo access to **gmjacob** (per assignment).
- Email the assignment contact with the GitHub/GitLab link.
# Unified_Assessment
