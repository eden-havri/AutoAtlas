PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS data_sources (
    id INTEGER PRIMARY KEY,
    source_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    country_code TEXT NOT NULL CHECK(length(country_code) = 2),
    event_kind TEXT NOT NULL CHECK(event_kind IN ('SALE', 'LISTING', 'USER_PURCHASE')),
    currency_code TEXT NOT NULL CHECK(length(currency_code) = 3),
    fx_to_usd REAL NOT NULL CHECK(fx_to_usd > 0),
    original_url TEXT,
    raw_filename TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,
    status TEXT NOT NULL CHECK(status IN ('RUNNING', 'COMPLETED', 'FAILED')),
    database_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_metrics (
    run_id INTEGER NOT NULL REFERENCES ingestion_runs(id) ON DELETE CASCADE,
    source_id INTEGER NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    metric_name TEXT NOT NULL,
    metric_value INTEGER NOT NULL CHECK(metric_value >= 0),
    PRIMARY KEY (run_id, source_id, metric_name)
);

CREATE TABLE IF NOT EXISTS manufacturers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS models (
    id INTEGER PRIMARY KEY,
    manufacturer_id INTEGER NOT NULL REFERENCES manufacturers(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    UNIQUE(manufacturer_id, normalized_name)
);

CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY,
    country_code TEXT NOT NULL CHECK(length(country_code) = 2),
    region TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    normalized_key TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS market_events (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES data_sources(id) ON DELETE RESTRICT,
    model_id INTEGER NOT NULL REFERENCES models(id) ON DELETE RESTRICT,
    location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE RESTRICT,
    event_kind TEXT NOT NULL CHECK(event_kind IN ('SALE', 'LISTING', 'USER_PURCHASE')),
    event_date TEXT,
    model_year INTEGER NOT NULL CHECK(model_year BETWEEN 1886 AND 2100),
    trim TEXT,
    body_style TEXT,
    transmission TEXT,
    fuel_type TEXT,
    engine_liters REAL CHECK(engine_liters IS NULL OR engine_liters > 0),
    drive_type TEXT,
    doors INTEGER CHECK(doors IS NULL OR doors BETWEEN 1 AND 10),
    seats INTEGER CHECK(seats IS NULL OR seats BETWEEN 1 AND 20),
    vin TEXT,
    odometer_km REAL CHECK(odometer_km IS NULL OR odometer_km >= 0),
    condition_score REAL CHECK(condition_score IS NULL OR condition_score BETWEEN 0 AND 5),
    fuel_consumption_l100km REAL CHECK(fuel_consumption_l100km IS NULL OR fuel_consumption_l100km > 0),
    annual_tax_original REAL CHECK(annual_tax_original IS NULL OR annual_tax_original >= 0),
    exterior_color TEXT,
    interior_color TEXT,
    seller TEXT,
    price_original REAL NOT NULL CHECK(price_original > 0),
    currency_code TEXT NOT NULL CHECK(length(currency_code) = 3),
    price_usd REAL NOT NULL CHECK(price_usd > 0),
    benchmark_original REAL CHECK(benchmark_original IS NULL OR benchmark_original > 0),
    benchmark_usd REAL CHECK(benchmark_usd IS NULL OR benchmark_usd > 0),
    source_record_key TEXT NOT NULL,
    imputed_fields TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_id, source_record_key)
);
