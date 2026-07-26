from typing import Any

from backend.analytics.forecast import ewma_forecast
from backend.database.repository import MarketRepository


class AnalyticsService:
    def __init__(self, repository: MarketRepository) -> None:
        self.repository = repository

    def dashboard(self) -> dict[str, Any]:
        return {
            "overview": self.repository.overview(),
            "sources": self.repository.source_summary(),
            "top_makes": self.repository.top_makes(),
            "year_curve": self.repository.global_year_curve()
        }

    def model(self, make: str, model: str, year: int | None, country: str | None, alpha: float) -> dict[str, Any] | None:
        profile = self.repository.model_profile(make, model)
        if not profile:
            return None
        monthly = self.repository.monthly_sales(make, model)
        return {
            "profile": profile,
            "estimate": self.repository.comparable_estimate(make, model, year, country),
            "year_curve": self.repository.model_year_curve(make, model),
            "monthly": monthly,
            "forecast": ewma_forecast(monthly, alpha=alpha)
        }
