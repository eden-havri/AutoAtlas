from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PurchaseInput(BaseModel):
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    model_year: int = Field(ge=1886, le=2100)
    purchase_date: date
    price: float = Field(gt=0, le=10_000_000)
    currency_code: Literal["USD", "GBP", "AUD", "EUR", "ILS"] = "USD"
    country_code: str = Field(min_length=2, max_length=2)
    region: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=80)
    odometer_km: float | None = Field(default=None, ge=0, le=2_000_000)

    @field_validator("make", "model", "country_code", "region", "city", mode="before")
    @classmethod
    def clean_text(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value


class ForecastSettings(BaseModel):
    alpha: float = Field(default=0.35, ge=0, le=1)
