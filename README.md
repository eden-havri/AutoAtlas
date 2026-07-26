# AutoAtlas

AutoAtlas is a compact Data Management course project built around one SQLite database that integrates three heterogeneous used-car datasets. The project focuses on preprocessing, schema design, constraints, indexes and SQL analytics; Django is only the presentation layer.

## Project structure

```text
AutoAtlas/
├── data/
│   └── autoatlas.sqlite3
├── preprocess/
│   ├── adapters/
│   │   ├── us_auction.py
│   │   ├── uk_listings.py
│   │   ├── australia.py
│   │   └── normalize.py
│   ├── raw/
│   │   ├── us_auction_car_prices.csv.gz
│   │   ├── uk_used_car.csv.gz
│   │   └── australia.csv.gz
│   ├── build_database.py
│   ├── download_datasets.py
│   ├── pipeline.py
│   ├── sources.json
│   └── validate_database.py
├── src/
│   ├── backend/
│   │   ├── analytics/
│   │   ├── database/
│   │   ├── domain/
│   │   └── services/
│   └── frontend/
│       ├── config/
│       └── web/
│           ├── templates/
│           └── static/
└── manage.py
```

`src/backend` contains all application-side SQLite access, SQL queries, analytics and transactional write logic. `src/frontend` contains only Django configuration, views, templates, CSS, JavaScript and chart rendering. `preprocess` is completely separate from the running application and owns raw datasets, source-specific parsers, normalization and database construction.

## Datasets

| Source | Meaning | Raw rows | Loaded rows |
|---|---|---:|---:|
| Used Car Auction Prices | Completed US auction sales | 558,837 | 548,412 |
| 100,000 UK Used Cars | UK asking-price listings | 99,186 | 97,711 |
| Australian Vehicle Prices | Australian asking-price listings | 16,733 | 16,504 |

The final database contains 662,627 canonical market records. Original source pages and exact download URLs are stored in `preprocess/sources.json`.

The preprocessing pipeline handles malformed rows, missing required fields, duplicate records, manufacturer aliases, incompatible schemas, miles-to-kilometres conversion, UK MPG conversion, structured Australian text fields, location normalization and fixed-reference currency conversion.

## Record types

`SALE` is a completed historical transaction with an actual sale date and final selling price. It is used for historical time-series analysis and EWMA forecasting.

`LISTING` is an asking-price snapshot. UK and Australian records remain listings because no completed transaction is known. They are useful for valuation and model-year comparisons but are never silently treated as sales.

`USER_PURCHASE` is a completed purchase inserted through the Django form. It uses the same canonical fact table while retaining explicit provenance.

## Database design

The normalized schema contains:

- `data_sources`: source provenance, semantic type, native currency and reference FX rate.
- `manufacturers`: canonical manufacturer dimension.
- `models`: canonical model dimension linked to manufacturers.
- `locations`: normalized country/region/city dimension.
- `market_events`: central fact table for sales, listings and user purchases.
- `ingestion_runs`: one audit row per full rebuild.
- `ingestion_metrics`: per-source cleaning and ingestion counters.
- `schema_meta`: schema version metadata.

The Data Management page contains the full database UML/ER diagram, every table and column, record-type semantics, important queries, index rationale and live `EXPLAIN QUERY PLAN` output.

## Main analytics

The application intentionally stays small:

- Overview: core database counts, largest manufacturers and average price by model year.
- Compare: compare two or three manufacturers or individual models across model years.
- Vehicle analysis: comparable SQL median valuation, model-year price curve and monthly completed-sale trend.
- EWMA forecast: lightweight forecast over the SQL-produced monthly sale series with a live alpha control from 0 to 1 and a residual-based 95% interval.
- Add purchase: validated, transactional and duplicate-safe write path.
- Data Management: schema, UML, audit metrics, SQL queries, indexes and query plans.

## Index strategy

Only three explicit indexes are created:

- `idx_events_model_year_price(model_id, model_year, price_usd)` supports model-year curves, model comparisons and comparable valuation.
- `idx_events_model_kind_date_price(model_id, event_kind, event_date, price_usd)` is a partial covering index for dated model/type time-series queries, especially monthly `SALE` aggregation for EWMA.
- `idx_events_source(source_id)` supports provenance and source-count queries.

SQLite also creates automatic indexes from the schema's `UNIQUE` constraints for normalized manufacturer/model/location resolution and source-record deduplication.

## Run

Python 3.11+ is supported; Python 3.12 is recommended.

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install and run:

```bash
python -m pip install --upgrade pip
pip install -e .
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

The populated `data/autoatlas.sqlite3` is already included.

## Rebuild the database

The preprocessing pipeline is independent of Django:

```bash
python preprocess/build_database.py
```

To re-download the source files:

```bash
python preprocess/download_datasets.py --force
```

Validate the database:

```bash
python preprocess/validate_database.py
```

## Tests

```bash
pip install -e ".[dev]"
python manage.py check
```
