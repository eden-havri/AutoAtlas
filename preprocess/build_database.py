import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for path in (ROOT, SRC):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from preprocess.pipeline import DatabaseBuilder, load_source_specs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "autoatlas.sqlite3")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "preprocess" / "raw")
    args = parser.parse_args()
    builder = DatabaseBuilder(
        database_path=args.database,
        schema_path=ROOT / "src" / "backend" / "database" / "schema.sql",
        raw_dir=args.raw_dir,
        source_specs=load_source_specs(ROOT / "preprocess" / "sources.json")
    )
    print(json.dumps(builder.build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
