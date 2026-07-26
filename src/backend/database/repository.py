import sqlite3
from pathlib import Path
from typing import Any

from backend.database.connection import connect
from backend.domain.normalization import normalize_key


class MarketRepository:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)

    def _read(self) -> sqlite3.Connection:
        return connect(self.database_path, readonly=True)

    def overview(self) -> dict[str, Any]:
        sql = """
        SELECT COUNT(*) AS observations,
               SUM(event_kind = 'SALE') AS sales,
               SUM(event_kind = 'LISTING') AS listings,
               SUM(event_kind = 'USER_PURCHASE') AS user_purchases,
               ROUND(AVG(price_usd), 2) AS avg_price_usd
        FROM market_events
        """
        with self._read() as conn:
            result = dict(conn.execute(sql).fetchone())
            result["models"] = conn.execute("SELECT COUNT(*) FROM models").fetchone()[0]
            result["manufacturers"] = conn.execute("SELECT COUNT(*) FROM manufacturers").fetchone()[0]
            return result

    def source_summary(self) -> list[dict[str, Any]]:
        sql = """
        SELECT s.name, s.country_code, s.event_kind, s.currency_code,
               COUNT(e.id) AS observations, MIN(e.event_date) AS first_date, MAX(e.event_date) AS last_date
        FROM data_sources s
        LEFT JOIN market_events e ON e.source_id = s.id
        WHERE s.source_key <> 'user_entries' OR e.id IS NOT NULL
        GROUP BY s.id
        ORDER BY observations DESC
        """
        with self._read() as conn:
            return [dict(row) for row in conn.execute(sql)]

    def top_makes(self, limit: int = 8) -> list[dict[str, Any]]:
        sql = """
        SELECT mf.name AS label, COUNT(*) AS observations, ROUND(AVG(e.price_usd), 2) AS avg_price_usd
        FROM market_events e
        JOIN models m ON m.id = e.model_id
        JOIN manufacturers mf ON mf.id = m.manufacturer_id
        GROUP BY mf.id
        ORDER BY observations DESC
        LIMIT ?
        """
        with self._read() as conn:
            return [dict(row) for row in conn.execute(sql, (limit,))]

    def global_year_curve(self) -> list[dict[str, Any]]:
        sql = """
        SELECT model_year AS label, ROUND(AVG(price_usd), 2) AS avg_price_usd, COUNT(*) AS observations
        FROM market_events
        WHERE price_usd BETWEEN 500 AND 500000
        GROUP BY model_year
        HAVING COUNT(*) >= 100
        ORDER BY model_year
        """
        with self._read() as conn:
            return [dict(row) for row in conn.execute(sql)]

    def comparison_options(self) -> dict[str, list[dict[str, Any]]]:
        with self._read() as conn:
            makes = [dict(row) for row in conn.execute(
                """
                SELECT mf.name AS label, mf.normalized_name AS value, COUNT(*) AS observations
                FROM market_events e JOIN models m ON m.id=e.model_id JOIN manufacturers mf ON mf.id=m.manufacturer_id
                GROUP BY mf.id ORDER BY observations DESC LIMIT 60
                """
            )]
            models = [dict(row) for row in conn.execute(
                """
                SELECT mf.name || ' ' || m.name AS label,
                       mf.normalized_name || '|||' || m.normalized_name AS value,
                       COUNT(*) AS observations
                FROM market_events e JOIN models m ON m.id=e.model_id JOIN manufacturers mf ON mf.id=m.manufacturer_id
                GROUP BY m.id HAVING COUNT(*) >= 20 ORDER BY observations DESC LIMIT 120
                """
            )]
        return {"makes": makes, "models": models}

    def compare_prices(self, kind: str, values: list[str]) -> list[dict[str, Any]]:
        values = [value for value in dict.fromkeys(values) if value][:3]
        if not values:
            return []
        if kind == "model":
            ids: list[int] = []
            labels: dict[int, str] = {}
            with self._read() as conn:
                for value in values:
                    try:
                        make_key, model_key = value.split("|||", 1)
                    except ValueError:
                        continue
                    row = conn.execute(
                        """
                        SELECT m.id, mf.name || ' ' || m.name AS label
                        FROM models m JOIN manufacturers mf ON mf.id=m.manufacturer_id
                        WHERE mf.normalized_name=? AND m.normalized_name=?
                        """,
                        (make_key, model_key)
                    ).fetchone()
                    if row:
                        ids.append(int(row["id"]))
                        labels[int(row["id"])] = row["label"]
                if not ids:
                    return []
                placeholders = ",".join("?" for _ in ids)
                rows = conn.execute(
                    f"""
                    SELECT model_id, model_year AS year, ROUND(AVG(price_usd),2) AS avg_price_usd, COUNT(*) AS observations
                    FROM market_events
                    WHERE model_id IN ({placeholders}) AND price_usd BETWEEN 500 AND 500000
                    GROUP BY model_id, model_year HAVING COUNT(*) >= 5
                    ORDER BY year
                    """,
                    ids
                ).fetchall()
            return [{**dict(row), "entity": labels[row["model_id"]]} for row in rows]

        placeholders = ",".join("?" for _ in values)
        sql = f"""
        SELECT mf.name AS entity, e.model_year AS year, ROUND(AVG(e.price_usd),2) AS avg_price_usd, COUNT(*) AS observations
        FROM market_events e
        JOIN models m ON m.id=e.model_id
        JOIN manufacturers mf ON mf.id=m.manufacturer_id
        WHERE mf.normalized_name IN ({placeholders}) AND e.price_usd BETWEEN 500 AND 500000
        GROUP BY mf.id, e.model_year HAVING COUNT(*) >= 20
        ORDER BY e.model_year
        """
        with self._read() as conn:
            return [dict(row) for row in conn.execute(sql, values)]

    def model_identity(self, value: str) -> dict[str, str] | None:
        try:
            make_key, model_key = value.split("|||", 1)
        except ValueError:
            return None
        with self._read() as conn:
            row = conn.execute(
                """SELECT mf.name AS make, m.name AS model
                   FROM models m JOIN manufacturers mf ON mf.id=m.manufacturer_id
                   WHERE mf.normalized_name=? AND m.normalized_name=? LIMIT 1""",
                (make_key, model_key)
            ).fetchone()
            return dict(row) if row else None

    def model_profile(self, make: str, model: str) -> dict[str, Any] | None:
        sql = """
        SELECT mf.name AS make, m.name AS model, COUNT(*) AS observations,
               SUM(e.event_kind='SALE') AS sales, SUM(e.event_kind='LISTING') AS listings,
               SUM(e.event_kind='USER_PURCHASE') AS user_purchases,
               ROUND(AVG(e.price_usd),2) AS avg_price_usd,
               MIN(e.model_year) AS oldest_year, MAX(e.model_year) AS newest_year
        FROM market_events e
        JOIN models m ON m.id=e.model_id
        JOIN manufacturers mf ON mf.id=m.manufacturer_id
        WHERE mf.normalized_name=? AND m.normalized_name=?
        GROUP BY m.id
        """
        with self._read() as conn:
            row = conn.execute(sql, (normalize_key(make), normalize_key(model))).fetchone()
            return dict(row) if row else None

    def comparable_estimate(self, make: str, model: str, year: int | None = None, country: str | None = None) -> dict[str, Any] | None:
        model_id = self._model_id(make, model)
        if model_id is None:
            return None
        clauses = ["e.model_id=?", "e.price_usd BETWEEN 500 AND 500000"]
        params: list[Any] = [model_id]
        joins = ""
        if year:
            clauses.append("e.model_year BETWEEN ? AND ?")
            params.extend([year - 2, year + 2])
        if country:
            joins = "JOIN locations l ON l.id=e.location_id"
            clauses.append("l.country_code=upper(?)")
            params.append(country)
        sql = f"""
        WITH comps AS (
            SELECT e.price_usd FROM market_events e {joins} WHERE {' AND '.join(clauses)}
        ), ranked AS (
            SELECT price_usd, ROW_NUMBER() OVER(ORDER BY price_usd) AS rn, COUNT(*) OVER() AS n FROM comps
        )
        SELECT COUNT(*) AS comparables, ROUND(AVG(price_usd),2) AS mean_usd,
               ROUND(AVG(CASE WHEN rn IN (CAST((n+1)/2 AS INTEGER), CAST((n+2)/2 AS INTEGER)) THEN price_usd END),2) AS median_usd,
               ROUND(MIN(price_usd),2) AS min_usd, ROUND(MAX(price_usd),2) AS max_usd
        FROM ranked
        """
        with self._read() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row and row["comparables"] else None

    def model_year_curve(self, make: str, model: str) -> list[dict[str, Any]]:
        model_id = self._model_id(make, model)
        if model_id is None:
            return []
        sql = """
        SELECT model_year AS label, ROUND(AVG(price_usd),2) AS avg_price_usd, COUNT(*) AS observations
        FROM market_events WHERE model_id=? AND price_usd BETWEEN 500 AND 500000
        GROUP BY model_year HAVING COUNT(*) >= 3 ORDER BY model_year
        """
        with self._read() as conn:
            return [dict(row) for row in conn.execute(sql, (model_id,))]

    def monthly_sales(self, make: str, model: str) -> list[dict[str, Any]]:
        model_id = self._model_id(make, model)
        if model_id is None:
            return []
        sql = """
        SELECT substr(event_date,1,7) AS month, ROUND(AVG(price_usd),2) AS avg_price_usd, COUNT(*) AS observations
        FROM market_events
        WHERE model_id=? AND event_kind='SALE' AND event_date IS NOT NULL
        GROUP BY month HAVING COUNT(*) >= 3 ORDER BY month
        """
        with self._read() as conn:
            return [dict(row) for row in conn.execute(sql, (model_id,))]

    def ingestion_audit(self) -> dict[str, Any]:
        sql = """
        SELECT s.name, s.source_key, im.metric_name, im.metric_value
        FROM ingestion_metrics im
        JOIN ingestion_runs ir ON ir.id=im.run_id
        JOIN data_sources s ON s.id=im.source_id
        WHERE ir.id=(SELECT MAX(id) FROM ingestion_runs WHERE status='COMPLETED')
        ORDER BY s.id, im.metric_name
        """
        with self._read() as conn:
            rows = conn.execute(sql).fetchall()
            run = conn.execute("SELECT * FROM ingestion_runs WHERE status='COMPLETED' ORDER BY id DESC LIMIT 1").fetchone()
        sources: dict[str, dict[str, Any]] = {}
        for row in rows:
            item = sources.setdefault(row["source_key"], {"name": row["name"], "metrics": {}})
            item["metrics"][row["metric_name"]] = row["metric_value"]
        return {"run": dict(run) if run else None, "sources": list(sources.values())}

    def schema_inventory(self) -> dict[str, list[dict[str, Any]]]:
        with self._read() as conn:
            tables = []
            for row in conn.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
                item = dict(row)
                item["columns"] = [dict(col) for col in conn.execute(f"PRAGMA table_info({row['name']})")]
                tables.append(item)
            indexes = [dict(row) for row in conn.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL ORDER BY name")]
        return {"tables": tables, "indexes": indexes}

    def query_plans(self) -> list[dict[str, Any]]:
        model_id = self._popular_model_id()
        if model_id is None:
            return []
        queries = [
            ("Model-year price curve", "SELECT model_year, AVG(price_usd) FROM market_events WHERE model_id=? GROUP BY model_year ORDER BY model_year", (model_id,)),
            ("Monthly sale trend", "SELECT substr(event_date,1,7), AVG(price_usd) FROM market_events WHERE model_id=? AND event_kind='SALE' AND event_date IS NOT NULL GROUP BY substr(event_date,1,7)", (model_id,)),
            ("Comparable valuation", "SELECT price_usd FROM market_events WHERE model_id=? AND model_year BETWEEN 2018 AND 2022 ORDER BY price_usd", (model_id,))
        ]
        with self._read() as conn:
            return [{"title": title, "plan": [row["detail"] for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]} for title, sql, params in queries]

    def _model_id(self, make: str, model: str) -> int | None:
        with self._read() as conn:
            row = conn.execute(
                """SELECT m.id FROM models m JOIN manufacturers mf ON mf.id=m.manufacturer_id
                   WHERE mf.normalized_name=? AND m.normalized_name=? LIMIT 1""",
                (normalize_key(make), normalize_key(model))
            ).fetchone()
            return int(row[0]) if row else None

    def _popular_model_id(self) -> int | None:
        with self._read() as conn:
            row = conn.execute("SELECT model_id FROM market_events GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
            return int(row[0]) if row else None
