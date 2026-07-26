RECORD_TYPES = [
    {
        "name": "SALE",
        "meaning": "A completed historical transaction. The US auction source supplies a real sale date and final selling price.",
        "use": "Used for time-series trends and EWMA forecasting because the date represents when a sale actually happened."
    },
    {
        "name": "LISTING",
        "meaning": "A vehicle advertised for sale at an asking price. UK and Australian sources are listing snapshots, not confirmed transactions.",
        "use": "Used for market-value comparisons and model-year price analysis, but not treated as completed sales."
    },
    {
        "name": "USER_PURCHASE",
        "meaning": "A purchase manually added through the application and stored transactionally in the same canonical event table.",
        "use": "Lets new purchases immediately participate in model-level analytics while keeping their provenance explicit."
    }
]

TABLES = [
    ("data_sources", "One row per imported source plus the user-entry source. Stores provenance, source country, native currency, fixed FX rate and the semantic record type."),
    ("manufacturers", "Normalized manufacturer dimension. Different spellings such as VW/Volkswagen are reconciled to one entity."),
    ("models", "Vehicle-model dimension linked to a manufacturer. The compound uniqueness rule prevents duplicate models within the same make."),
    ("locations", "Normalized country/region/city dimension reused by market records."),
    ("market_events", "Central fact table. Each row is a sale, listing or user purchase with vehicle, location, price, date and optional technical attributes."),
    ("ingestion_runs", "Audit header for each full preprocessing/database-build run."),
    ("ingestion_metrics", "Per-source quality counters for rows seen, loaded, malformed, invalid and deduplicated."),
    ("schema_meta", "Small key/value table storing the database schema version.")
]

QUERIES = [
    {
        "title": "Comparable market valuation",
        "where": "Vehicle analysis page",
        "what": "Filters one model, optionally ±2 model years and one country, then computes mean/range and an exact SQL median with ROW_NUMBER() and COUNT() window functions.",
        "why": "It turns raw comparable records into a defensible current market estimate without loading all prices into Python.",
        "sql": "WITH comps AS (...) SELECT AVG(CASE WHEN rn IN (...) THEN price_usd END) AS median_usd FROM ranked"
    },
    {
        "title": "Brand/model price comparison",
        "where": "Compare page",
        "what": "Groups normalized USD prices by selected manufacturer or model and model_year, returning only years with enough observations.",
        "why": "It makes depreciation/value differences between two or three vehicles directly comparable over model years.",
        "sql": "SELECT entity, model_year, AVG(price_usd) FROM ... GROUP BY entity, model_year ORDER BY model_year"
    },
    {
        "title": "Monthly sale trend",
        "where": "Vehicle analysis → EWMA",
        "what": "Restricts records to SALE, groups event_date by YYYY-MM and computes monthly average price and support count.",
        "why": "SQLite performs filtering and aggregation; Python receives only a small monthly series for the EWMA forecast.",
        "sql": "SELECT substr(event_date,1,7), AVG(price_usd) FROM market_events WHERE model_id=? AND event_kind='SALE' GROUP BY 1"
    },
    {
        "title": "Source and ingestion audit",
        "where": "Overview and Data management",
        "what": "Joins data_sources, market_events and ingestion audit tables to expose source counts, date coverage and cleaning outcomes.",
        "why": "It preserves provenance and makes preprocessing decisions visible instead of hiding them behind the dashboard.",
        "sql": "SELECT source_id, COUNT(*) FROM market_events GROUP BY source_id"
    }
]

INDEXES = [
    ("idx_events_model_year_price", "market_events(model_id, model_year, price_usd)", "The main analytical covering index. SQLite uses it for model-year curves, model comparisons and comparable valuation; after locating a model it can read year and price directly from the index."),
    ("idx_events_model_kind_date_price", "market_events(model_id, event_kind, event_date, price_usd) WHERE event_date IS NOT NULL", "Used by the monthly SALE trend that feeds EWMA. Model and record type are filtered first, event dates are already ordered for monthly grouping, and undated listing snapshots are excluded from the index."),
    ("idx_events_source", "market_events(source_id)", "Speeds source-level counts and provenance summaries by avoiding repeated full-table scans per source."),
    ("Automatic UNIQUE indexes", "manufacturers(normalized_name), models(manufacturer_id, normalized_name), locations(normalized_key), market_events(source_id, source_record_key)", "SQLite creates these automatically from UNIQUE constraints. They speed entity resolution and guarantee deduplication without redundant explicit indexes.")
]
