import argparse
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "autoatlas.sqlite3")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    with sqlite3.connect(args.database) as conn:
        check = "integrity_check" if args.full else "quick_check"
        result = conn.execute(f"PRAGMA {check}").fetchone()[0]
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    if result != "ok" or violations:
        raise SystemExit(f"validation failed: {check}={result}, foreign_keys={len(violations)}")
    print(f"{check}: ok")
    print("foreign_key_check: 0 violations")


if __name__ == "__main__":
    main()
