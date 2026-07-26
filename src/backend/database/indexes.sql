CREATE INDEX IF NOT EXISTS idx_events_model_year_price
ON market_events(model_id, model_year, price_usd);

CREATE INDEX IF NOT EXISTS idx_events_model_kind_date_price
ON market_events(model_id, event_kind, event_date, price_usd)
WHERE event_date IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_events_source
ON market_events(source_id);
