import argparse
import gzip
import json
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREPROCESS = ROOT / "preprocess"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((PREPROCESS / "sources.json").read_text(encoding="utf-8"))
    destination = PREPROCESS / "raw"
    destination.mkdir(parents=True, exist_ok=True)
    for source in manifest:
        target = destination / source["raw_filename"]
        if target.exists() and not args.force:
            print(f"skip {target.name}")
            continue
        request = urllib.request.Request(source["download_url"], headers={"User-Agent": "AutoAtlas/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response, gzip.open(target, "wb") as output:
            shutil.copyfileobj(response, output)
        print(f"downloaded {target.name}")


if __name__ == "__main__":
    main()
