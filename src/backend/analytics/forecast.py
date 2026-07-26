import math
import statistics
from typing import Any


def _add_months(value: str, months: int) -> str:
    year, month = map(int, value.split("-"))
    index = year * 12 + month - 1 + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def ewma_forecast(rows: list[dict[str, Any]], horizon: int = 6, alpha: float = 0.35) -> dict[str, Any]:
    if len(rows) < 4:
        return {"available": False, "reason": "At least four monthly observations are required."}
    values = [float(row["avg_price_usd"]) for row in rows]
    months = [str(row["month"]) for row in rows]
    smooth: list[float] = [values[0]]
    for value in values[1:]:
        smooth.append(alpha * value + (1 - alpha) * smooth[-1])
    recent = smooth[-min(6, len(smooth)):]
    if len(recent) > 1:
        deltas = [b - a for a, b in zip(recent, recent[1:], strict=False)]
        trend = statistics.fmean(deltas)
    else:
        trend = 0.0
    residuals = [value - fitted for value, fitted in zip(values, smooth, strict=False)]
    sigma = statistics.stdev(residuals) if len(residuals) > 1 else 0.0
    future = []
    last = smooth[-1]
    for step in range(1, horizon + 1):
        estimate = max(0.0, last + trend * step)
        width = 1.96 * sigma * math.sqrt(step)
        future.append({
            "month": _add_months(months[-1], step),
            "forecast": round(estimate, 2),
            "lower": round(max(0.0, estimate - width), 2),
            "upper": round(estimate + width, 2)
        })
    return {
        "available": True,
        "alpha": alpha,
        "historical_mean": round(statistics.fmean(values), 2),
        "history": [
            {"month": month, "actual": round(value, 2), "ewma": round(fitted, 2)}
            for month, value, fitted in zip(months, values, smooth, strict=False)
        ],
        "forecast": future
    }
