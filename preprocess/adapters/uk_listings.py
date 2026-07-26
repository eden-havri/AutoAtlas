from typing import Iterator

import pandas as pd
from pydantic import ValidationError

from preprocess.models import CanonicalEvent, IngestionBatch
from preprocess.adapters.base import SourceAdapter
from preprocess.adapters.normalize import canonical_make, canonical_model, clean_text, mpg_uk_to_l100km, parse_float, parse_int, positive, stable_key


class UKListingsAdapter(SourceAdapter):
    def batches(self) -> Iterator[IngestionBatch]:
        reader = pd.read_csv(self.raw_path, chunksize=self.chunk_size, on_bad_lines="skip", low_memory=False, compression="infer")
        for frame in reader:
            events: list[CanonicalEvent] = []
            invalid = 0
            for row in frame.itertuples(index=False):
                make = canonical_make(row.brand)
                model = canonical_model(row.model)
                year = parse_int(row.year)
                price = positive(row.price)
                if not make or not model or year is None or price is None or not 1886 <= year <= 2100:
                    invalid += 1
                    continue
                mileage = parse_float(row.mileage)
                odometer_km = mileage * 1.609344 if mileage is not None and mileage >= 0 else None
                engine = positive(row.engineSize)
                tax = parse_float(row.tax)
                if tax is not None and tax < 0:
                    tax = None
                try:
                    events.append(CanonicalEvent(
                        source_record_key=stable_key(row.brand, row.model, row.year, row.price, row.transmission, row.mileage, row.fuelType, row.tax, row.mpg, row.engineSize),
                        make=make,
                        model=model,
                        country_code="GB",
                        event_kind="LISTING",
                        model_year=year,
                        transmission=clean_text(row.transmission, title=True),
                        fuel_type=clean_text(row.fuelType, title=True),
                        engine_liters=engine,
                        odometer_km=odometer_km,
                        fuel_consumption_l100km=mpg_uk_to_l100km(row.mpg),
                        annual_tax_original=tax,
                        price_original=price,
                        currency_code="GBP",
                        price_usd=price * self.spec.fx_to_usd
                    ))
                except ValidationError:
                    invalid += 1
            yield IngestionBatch(events=events, parsed_rows=len(frame), invalid_rows=invalid)
