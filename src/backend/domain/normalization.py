import hashlib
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
    "bmw": "BMW",
    "gmc": "GMC",
    "mini": "MINI",
    "ram": "RAM",
    "mg": "MG"
}


def normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def canonical_make(value: str) -> str:
    text = " ".join(value.split())
    key = normalize_key(text)
    return MAKE_ALIASES.get(key, text if text.isupper() and len(text) <= 5 else text.title())


def canonical_model(value: str) -> str:
    return " ".join(value.split())


def stable_key(*values: Any) -> str:
    payload = "\x1f".join("" if value is None else str(value).strip().lower() for value in values)
    return hashlib.blake2b(payload.encode(), digest_size=16).hexdigest()
