import hashlib
import math
import re
from typing import Any


MAKE_ALIASES = {
    "vw": "Volkswagen",
    "volkswagen": "Volkswagen",
    "mercedes": "Mercedes-Benz",
    "mercedes benz": "Mercedes-Benz",
    "mercedes-benz": "Mercedes-Benz",
    "landrover": "Land Rover",
    "land rover": "Land Rover",
    "rolls royce": "Rolls-Royce",
    "rolls-royce": "Rolls-Royce",
    "aston martin": "Aston Martin",
    "alfa romeo": "Alfa Romeo",
    "bmw": "BMW",
    "gmc": "GMC",
    "mini": "MINI",
    "ram": "RAM",
    "mg": "MG"
}


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    text = str(value).strip().lower()
    return text in {"", "nan", "none", "null", "n/a", "na", "-"}


def clean_text(value: Any, *, title: bool = False) -> str | None:
    if is_missing(value):
        return None
    text = " ".join(str(value).strip().split())
    return text.title() if title else text


def normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def canonical_make(value: Any) -> str | None:
    text = clean_text(value)
    if text is None:
        return None
    key = normalize_key(text)
    if key in MAKE_ALIASES:
        return MAKE_ALIASES[key]
    if text.isupper() and len(text) <= 5:
        return text
    return text.title()


def canonical_model(value: Any) -> str | None:
    text = clean_text(value)
    return text


def parse_float(value: Any) -> float | None:
    if is_missing(value):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    match = re.search(r"-?\d+(?:\.\d+)?", str(value).replace(",", ""))
    if not match:
        return None
    try:
        number = float(match.group())
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def parse_int(value: Any) -> int | None:
    number = parse_float(value)
    return int(round(number)) if number is not None else None


def positive(value: Any) -> float | None:
    number = parse_float(value)
    return number if number is not None and number > 0 else None


def stable_key(*values: Any) -> str:
    payload = "\x1f".join("" if is_missing(v) else str(v).strip().lower() for v in values)
    return hashlib.blake2b(payload.encode("utf-8"), digest_size=16).hexdigest()


def split_location(value: Any, fallback_region: Any = None) -> tuple[str, str]:
    text = clean_text(value)
    region = clean_text(fallback_region) or ""
    if not text:
        return "", region
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if len(parts) >= 2:
        return parts[0], region or parts[-1]
    return parts[0], region


def parse_engine_liters(value: Any) -> float | None:
    if is_missing(value):
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*[lL]\b", str(value))
    return float(match.group(1)) if match else positive(value)


def parse_l100km(value: Any) -> float | None:
    if is_missing(value):
        return None
    number = positive(value)
    if number is None or number > 100:
        return None
    return number


def mpg_uk_to_l100km(value: Any) -> float | None:
    mpg = positive(value)
    if mpg is None:
        return None
    return 282.481 / mpg
