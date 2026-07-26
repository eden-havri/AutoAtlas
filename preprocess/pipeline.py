import csv
import gzip
import json
import sqlite3
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

from pydantic import TypeAdapter

from preprocess.models import CanonicalEvent, SourceSpec
from preprocess.adapters.australia import AustraliaListingsAdapter
from preprocess.adapters.base import SourceAdapter
from preprocess.adapters.normalize import normalize_key
from preprocess.adapters.uk_listings import UKListingsAdapter
from preprocess.adapters.us_auction import USAuctionAdapter


DATABASE_VERSION = "1.1"
ADAPTERS: dict[str, type[SourceAdapter]] = {
    "us_auction": USAuctionAdapter,
    "uk_listings": UKListingsAdapter,
    "au_listings": AustraliaListingsAdapter
}


class DatabaseBuilder:
    def __init__(self, database_path: Path, schema_path: Path, raw_dir: Path, source_specs: list[SourceSpec]) -> None:
        self.database_path = database_path
        self.schema_path = schema_path
        self.raw_dir = raw_dir
        self.source_specs = source_specs
        self.conn: sqlite3.Connection | None = None
        self.source_ids: dict[str, int] = {}
        self.manufacturers: dict[str, int] = {}
        self.models: dict[tuple[int, str], int] = {}
        self.locations: dict[str, int] = {}

    def build(self) -> dict[str, dict[str, int]]:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        if self.database_path.exists():
            self.database_path.unlink()
        self.conn = sqlite3.connect(self.database_path)
        self.conn.row_factory = sqlite3.Row
        self._configure()
        self.conn.executescript(self.schema_path.read_text(encoding="utf-8"))
        self.conn.execute("INSERT OR REPLACE INTO schema_meta(key, value) VALUES('version', ?)", (DATABASE_VERSION,))
        self._register_sources()
        run_id = self.conn.execute(
            "INSERT INTO ingestion_runs(status, database_version) VALUES('RUNNING', ?)",
            (DATABASE_VERSION,)
        ).lastrowid
        summary: dict[str, dict[str, int]] = {}
        try:
            for spec in self.source_specs:
                summary[spec.key] = self._ingest_source(run_id, spec)
            self.conn.executescript((self.schema_path.parent / "indexes.sql").read_text(encoding="utf-8"))
            self.conn.execute(
                "UPDATE ingestion_runs SET completed_at = ?, status = 'COMPLETED' WHERE id = ?",
                (datetime.now(timezone.utc).isoformat(), run_id)
            )
            self.conn.commit()
            self.conn.execute("ANALYZE")
            self.conn.execute("PRAGMA optimize")
            self.conn.commit()
            self._verify()
            return summary
        except Exception:
            self.conn.rollback()
            self.conn.execute(
                "UPDATE ingestion_runs SET completed_at = ?, status = 'FAILED' WHERE id = ?",
                (datetime.now(timezone.utc).isoformat(), run_id)
            )
            self.conn.commit()
            raise
        finally:
            self.conn.close()

    def _configure(self) -> None:
        assert self.conn is not None
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = DELETE")
        self.conn.execute("PRAGMA synchronous = NORMAL")
        self.conn.execute("PRAGMA temp_store = MEMORY")
        self.conn.execute("PRAGMA cache_size = -200000")

    def _register_sources(self) -> None:
        assert self.conn is not None
        for spec in self.source_specs:
            cursor = self.conn.execute(
                """
                INSERT INTO data_sources(source_key, name, country_code, event_kind, currency_code, fx_to_usd, original_url, raw_filename)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (spec.key, spec.name, spec.country_code, spec.event_kind, spec.currency_code, spec.fx_to_usd, spec.original_url, spec.raw_filename)
            )
            self.source_ids[spec.key] = int(cursor.lastrowid)
        cursor = self.conn.execute(
            """
            INSERT INTO data_sources(source_key, name, country_code, event_kind, currency_code, fx_to_usd, original_url, raw_filename)
            VALUES('user_entries', 'User-added purchases', 'ZZ', 'USER_PURCHASE', 'USD', 1.0, NULL, NULL)
            """
        )
        self.source_ids["user_entries"] = int(cursor.lastrowid)
        self.conn.commit()

    def _ingest_source(self, run_id: int, spec: SourceSpec) -> dict[str, int]:
        assert self.conn is not None
        path = self.raw_dir / spec.raw_filename
        if not path.exists():
            raise FileNotFoundError(path)
        adapter = ADAPTERS[spec.key](spec, path)
        parsed = 0
        invalid = 0
        accepted = 0
        duplicates = 0
        for batch in adapter.batches():
            parsed += batch.parsed_rows
            invalid += batch.invalid_rows
            inserted = self._insert_events(spec.key, batch.events)
            accepted += inserted
            duplicates += len(batch.events) - inserted
        physical_rows = max(0, count_data_lines(path))
        parser_rejected = max(0, physical_rows - parsed)
        metrics = {
            "rows_seen": physical_rows,
            "rows_parsed": parsed,
            "parser_rejected": parser_rejected,
            "invalid_or_missing_required": invalid,
            "duplicates_rejected": duplicates,
            "rows_loaded": accepted
        }
        source_id = self.source_ids[spec.key]
        self.conn.executemany(
            "INSERT INTO ingestion_metrics(run_id, source_id, metric_name, metric_value) VALUES(?, ?, ?, ?)",
            [(run_id, source_id, name, value) for name, value in metrics.items()]
        )
        self.conn.commit()
        return metrics

    def _insert_events(self, source_key: str, events: Iterable[CanonicalEvent]) -> int:
        assert self.conn is not None
        rows = []
        source_id = self.source_ids[source_key]
        for event in events:
            manufacturer_id = self._manufacturer_id(event.make)
            model_id = self._model_id(manufacturer_id, event.model)
            location_id = self._location_id(event.country_code, event.region, event.city)
            rows.append((
                source_id,
                model_id,
                location_id,
                event.event_kind,
                event.event_date.isoformat() if event.event_date else None,
                event.model_year,
                event.trim,
                event.body_style,
                event.transmission,
                event.fuel_type,
                event.engine_liters,
                event.drive_type,
                event.doors,
                event.seats,
                event.vin,
                event.odometer_km,
                event.condition_score,
                event.fuel_consumption_l100km,
                event.annual_tax_original,
                event.exterior_color,
                event.interior_color,
                event.seller,
                event.price_original,
                event.currency_code,
                event.price_usd,
                event.benchmark_original,
                event.benchmark_usd,
                event.source_record_key,
                event.imputed_fields
            ))
        if not rows:
            return 0
        before = self.conn.total_changes
        self.conn.executemany(
            """
            INSERT OR IGNORE INTO market_events(
                source_id, model_id, location_id, event_kind, event_date, model_year,
                trim, body_style, transmission, fuel_type, engine_liters, drive_type,
                doors, seats, vin, odometer_km, condition_score, fuel_consumption_l100km,
                annual_tax_original, exterior_color, interior_color, seller, price_original,
                currency_code, price_usd, benchmark_original, benchmark_usd, source_record_key,
                imputed_fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows
        )
        return self.conn.total_changes - before

    def _manufacturer_id(self, name: str) -> int:
        assert self.conn is not None
        key = normalize_key(name)
        cached = self.manufacturers.get(key)
        if cached is not None:
            return cached
        cursor = self.conn.execute(
            "INSERT OR IGNORE INTO manufacturers(name, normalized_name) VALUES(?, ?)",
            (name, key)
        )
        if cursor.rowcount == 1:
            identifier = int(cursor.lastrowid)
        else:
            identifier = int(self.conn.execute("SELECT id FROM manufacturers WHERE normalized_name = ?", (key,)).fetchone()[0])
        self.manufacturers[key] = identifier
        return identifier

    def _model_id(self, manufacturer_id: int, name: str) -> int:
        assert self.conn is not None
        key = normalize_key(name)
        cache_key = (manufacturer_id, key)
        cached = self.models.get(cache_key)
        if cached is not None:
            return cached
        cursor = self.conn.execute(
            "INSERT OR IGNORE INTO models(manufacturer_id, name, normalized_name) VALUES(?, ?, ?)",
            (manufacturer_id, name, key)
        )
        if cursor.rowcount == 1:
            identifier = int(cursor.lastrowid)
        else:
            identifier = int(self.conn.execute(
                "SELECT id FROM models WHERE manufacturer_id = ? AND normalized_name = ?",
                (manufacturer_id, key)
            ).fetchone()[0])
        self.models[cache_key] = identifier
        return identifier

    def _location_id(self, country: str, region: str, city: str) -> int:
        assert self.conn is not None
        region = region or ""
        city = city or ""
        key = f"{country.lower()}|{normalize_key(region)}|{normalize_key(city)}"
        cached = self.locations.get(key)
        if cached is not None:
            return cached
        cursor = self.conn.execute(
            "INSERT OR IGNORE INTO locations(country_code, region, city, normalized_key) VALUES(?, ?, ?, ?)",
            (country.upper(), region, city, key)
        )
        if cursor.rowcount == 1:
            identifier = int(cursor.lastrowid)
        else:
            identifier = int(self.conn.execute("SELECT id FROM locations WHERE normalized_key = ?", (key,)).fetchone()[0])
        self.locations[key] = identifier
        return identifier

    def _verify(self) -> None:
        assert self.conn is not None
        integrity = self.conn.execute("PRAGMA quick_check").fetchone()[0]
        foreign_keys = self.conn.execute("PRAGMA foreign_key_check").fetchall()
        if integrity != "ok" or foreign_keys:
            raise RuntimeError(f"Database verification failed: integrity={integrity}, foreign_keys={len(foreign_keys)}")


def count_data_lines(path: Path) -> int:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        next(reader, None)
        return sum(1 for _ in reader)


def load_source_specs(path: Path) -> list[SourceSpec]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return TypeAdapter(list[SourceSpec]).validate_python(payload)
