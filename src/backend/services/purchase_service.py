from pathlib import Path

from backend.database.connection import transaction
from backend.domain.models import PurchaseInput
from backend.domain.normalization import canonical_make, canonical_model, normalize_key, stable_key


FX_TO_USD = {"USD": 1.0, "GBP": 1.27, "AUD": 0.66, "EUR": 1.08, "ILS": 0.29}


class PurchaseService:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)

    def add(self, purchase: PurchaseInput) -> int:
        make = canonical_make(purchase.make)
        model = canonical_model(purchase.model)
        key = stable_key(make, model, purchase.model_year, purchase.purchase_date, purchase.price,
                         purchase.currency_code, purchase.country_code, purchase.region, purchase.city,
                         purchase.odometer_km)
        with transaction(self.database_path) as conn:
            source_id = conn.execute("SELECT id FROM data_sources WHERE source_key='user_entries'").fetchone()[0]
            make_key = normalize_key(make)
            conn.execute("INSERT OR IGNORE INTO manufacturers(name, normalized_name) VALUES(?,?)", (make, make_key))
            manufacturer_id = conn.execute("SELECT id FROM manufacturers WHERE normalized_name=?", (make_key,)).fetchone()[0]
            model_key = normalize_key(model)
            conn.execute("INSERT OR IGNORE INTO models(manufacturer_id,name,normalized_name) VALUES(?,?,?)",
                         (manufacturer_id, model, model_key))
            model_id = conn.execute("SELECT id FROM models WHERE manufacturer_id=? AND normalized_name=?",
                                    (manufacturer_id, model_key)).fetchone()[0]
            country = purchase.country_code.upper()
            region, city = purchase.region or "", purchase.city or ""
            location_key = f"{country.lower()}|{normalize_key(region)}|{normalize_key(city)}"
            conn.execute("INSERT OR IGNORE INTO locations(country_code,region,city,normalized_key) VALUES(?,?,?,?)",
                         (country, region, city, location_key))
            location_id = conn.execute("SELECT id FROM locations WHERE normalized_key=?", (location_key,)).fetchone()[0]
            conn.execute(
                """
                INSERT OR IGNORE INTO market_events(
                    source_id,model_id,location_id,event_kind,event_date,model_year,odometer_km,
                    price_original,currency_code,price_usd,source_record_key
                ) VALUES(?,?,?,'USER_PURCHASE',?,?,?,?,?,?,?)
                """,
                (source_id, model_id, location_id, purchase.purchase_date.isoformat(), purchase.model_year,
                 purchase.odometer_km, purchase.price, purchase.currency_code,
                 purchase.price * FX_TO_USD[purchase.currency_code], key)
            )
            return int(conn.execute("SELECT id FROM market_events WHERE source_id=? AND source_record_key=?",
                                    (source_id, key)).fetchone()[0])
