from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SourceSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    name: str
    country_code: str = Field(min_length=2, max_length=2)
    event_kind: Literal["SALE", "LISTING"]
    currency_code: str = Field(min_length=3, max_length=3)
    fx_to_usd: float = Field(gt=0)
    raw_filename: str
    original_url: str
    download_url: str

    @property
    def raw_path(self) -> Path:
        return Path(self.raw_filename)


class CanonicalEvent(BaseModel):
    source_record_key: str
    make: str
    model: str
    country_code: str
    region: str = ""
    city: str = ""
    event_kind: Literal["SALE", "LISTING"]
    event_date: date | None = None
    model_year: int = Field(ge=1886, le=2100)
    trim: str | None = None
    body_style: str | None = None
    transmission: str | None = None
    fuel_type: str | None = None
    engine_liters: float | None = Field(default=None, gt=0)
    drive_type: str | None = None
    doors: int | None = Field(default=None, ge=1, le=10)
    seats: int | None = Field(default=None, ge=1, le=20)
    vin: str | None = None
    odometer_km: float | None = Field(default=None, ge=0)
    condition_score: float | None = Field(default=None, ge=0, le=5)
    fuel_consumption_l100km: float | None = Field(default=None, gt=0)
    annual_tax_original: float | None = Field(default=None, ge=0)
    exterior_color: str | None = None
    interior_color: str | None = None
    seller: str | None = None
    price_original: float = Field(gt=0)
    currency_code: str = Field(min_length=3, max_length=3)
    price_usd: float = Field(gt=0)
    benchmark_original: float | None = Field(default=None, gt=0)
    benchmark_usd: float | None = Field(default=None, gt=0)
    imputed_fields: str = ""


class IngestionBatch(BaseModel):
    events: list[CanonicalEvent]
    parsed_rows: int
    invalid_rows: int
