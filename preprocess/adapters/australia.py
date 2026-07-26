import re
from typing import Iterator

import pandas as pd
from pydantic import ValidationError

from preprocess.models import CanonicalEvent, IngestionBatch
from preprocess.adapters.base import SourceAdapter
from preprocess.adapters.normalize import canonical_make, clean_text, parse_engine_liters, parse_int, parse_l100km, positive, split_location, stable_key


def model_name(value: object, make: str, year: int) -> str | None:
    text = clean_text(value)
    if not text:
        return None
    text = re.sub(rf"^{year}\s+", "", text, flags=re.IGNORECASE)
    text = re.sub(rf"^{re.escape(make)}\s+", "", text, flags=re.IGNORECASE)
    return " ".join(text.split()) or None


def split_colors(value: object) -> tuple[str | None, str | None]:
    text = clean_text(value)
    if not text:
        return None, None
    parts = [clean_text(part, title=True) for part in text.split("/")]
    return parts[0], parts[1] if len(parts) > 1 else None


class AustraliaListingsAdapter(SourceAdapter):
    def batches(self) -> Iterator[IngestionBatch]:
        reader = pd.read_csv(self.raw_path, chunksize=self.chunk_size, on_bad_lines="skip", low_memory=False, compression="infer")
        for frame in reader:
            events: list[CanonicalEvent] = []
            invalid = 0
            for row in frame.itertuples(index=False, name="Row"):
                make = canonical_make(row.Brand)
                year = parse_int(row.Year)
                price = positive(row.Price)
                model = model_name(row.Model, make or "", year or 0) if make and year else None
                if not make or not model or year is None or price is None or not 1886 <= year <= 2100:
                    invalid += 1
                    continue
                city, region = split_location(row.Location, row.States)
                exterior, interior = split_colors(row.ColourExtInt)
                odometer = positive(row.Kilometres)
                try:
                    events.append(CanonicalEvent(
                        source_record_key=stable_key(row.Brand, row.Year, row.Model, row.Title, row.UsedOrNew, row.Kilometres, row.Location, row.Price),
                        make=make,
                        model=model,
                        country_code="AU",
                        region=region,
                        city=city,
                        event_kind="LISTING",
                        model_year=year,
                        body_style=clean_text(row.BodyType, title=True),
                        transmission=clean_text(row.Transmission, title=True),
                        fuel_type=clean_text(row.FuelType, title=True),
                        engine_liters=parse_engine_liters(row.Engine),
                        drive_type=clean_text(row.DriveType, title=True),
                        doors=parse_int(row.Doors),
                        seats=parse_int(row.Seats),
                        odometer_km=odometer,
                        fuel_consumption_l100km=parse_l100km(row.FuelConsumption),
                        exterior_color=exterior,
                        interior_color=interior,
                        price_original=price,
                        currency_code="AUD",
                        price_usd=price * self.spec.fx_to_usd
                    ))
                except ValidationError:
                    invalid += 1
            yield IngestionBatch(events=events, parsed_rows=len(frame), invalid_rows=invalid)
