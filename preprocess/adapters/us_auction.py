from typing import Iterator

import pandas as pd
from pydantic import ValidationError

from preprocess.models import CanonicalEvent, IngestionBatch
from preprocess.adapters.base import SourceAdapter
from preprocess.adapters.normalize import canonical_make, canonical_model, clean_text, parse_float, parse_int, positive, stable_key


class USAuctionAdapter(SourceAdapter):
    def batches(self) -> Iterator[IngestionBatch]:
        reader = pd.read_csv(
            self.raw_path,
            chunksize=self.chunk_size,
            on_bad_lines="skip",
            low_memory=False,
            compression="infer"
        )
        for frame in reader:
            events: list[CanonicalEvent] = []
            invalid = 0
            dates = pd.to_datetime(
                frame["saledate"].astype("string").str.replace(r"\s+GMT.*$", "", regex=True),
                format="%a %b %d %Y %H:%M:%S",
                errors="coerce"
            )
            for row, parsed_date in zip(frame.itertuples(index=False), dates, strict=False):
                make = canonical_make(row.make)
                model = canonical_model(row.model)
                year = parse_int(row.year)
                price = positive(row.sellingprice)
                if not make or not model or year is None or price is None or not 1886 <= year <= 2100:
                    invalid += 1
                    continue
                odometer_miles = parse_float(row.odometer)
                odometer_km = odometer_miles * 1.609344 if odometer_miles is not None and odometer_miles >= 0 else None
                benchmark = positive(row.mmr)
                condition = parse_float(row.condition)
                if condition is not None and not 0 <= condition <= 5:
                    condition = None
                event_date = None if pd.isna(parsed_date) else parsed_date.date()
                try:
                    events.append(CanonicalEvent(
                        source_record_key=stable_key(row.vin, row.saledate, row.sellingprice, row.odometer, row.seller),
                        make=make,
                        model=model,
                        country_code="US",
                        region=(clean_text(row.state) or "").upper(),
                        city="",
                        event_kind="SALE",
                        event_date=event_date,
                        model_year=year,
                        trim=clean_text(row.trim),
                        body_style=clean_text(row.body, title=True),
                        transmission=clean_text(row.transmission, title=True),
                        vin=(clean_text(row.vin) or "").upper() or None,
                        odometer_km=odometer_km,
                        condition_score=condition,
                        exterior_color=clean_text(row.color, title=True),
                        interior_color=clean_text(row.interior, title=True),
                        seller=clean_text(row.seller),
                        price_original=price,
                        currency_code="USD",
                        price_usd=price,
                        benchmark_original=benchmark,
                        benchmark_usd=benchmark
                    ))
                except ValidationError:
                    invalid += 1
            yield IngestionBatch(events=events, parsed_rows=len(frame), invalid_rows=invalid)
