from datetime import date
from typing import Any
from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from pydantic import ValidationError

from backend.analytics.service import AnalyticsService
from backend.database.catalog import INDEXES, QUERIES, RECORD_TYPES, TABLES
from backend.database.repository import MarketRepository
from backend.domain.models import ForecastSettings, PurchaseInput
from backend.services.purchase_service import PurchaseService


def repo() -> MarketRepository:
    return MarketRepository(settings.AUTOATLAS_DB)


def analytics() -> AnalyticsService:
    return AnalyticsService(repo())


def dashboard(request):
    data = analytics().dashboard()
    data["model_options"] = repo().comparison_options()["models"][:80]
    data["record_types"] = RECORD_TYPES
    return render(request, "web/dashboard.html", data)


def compare(request):
    options = repo().comparison_options()
    kind = request.GET.get("kind") if request.GET.get("kind") in {"make", "model"} else "make"
    available = options["models" if kind == "model" else "makes"]
    selected = [request.GET.get(name, "") for name in ("first", "second", "third")]
    selected = [value for value in selected if value]
    if not selected:
        selected = [item["value"] for item in available[:2]]
    rows = repo().compare_prices(kind, selected)
    labels = {item["value"]: item["label"] for item in available}
    slots = [
        {"name": "first", "label": "Vehicle 1", "selected": selected[0] if len(selected) > 0 else "", "required": True},
        {"name": "second", "label": "Vehicle 2", "selected": selected[1] if len(selected) > 1 else "", "required": True},
        {"name": "third", "label": "Optional third", "selected": selected[2] if len(selected) > 2 else "", "required": False}
    ]
    return render(request, "web/compare.html", {
        "kind": kind,
        "options": available,
        "slots": slots,
        "selected_labels": [labels.get(value, value) for value in selected],
        "comparison": rows
    })


def vehicle(request):
    make = (request.GET.get("make") or "").strip()
    model = (request.GET.get("model") or "").strip()
    vehicle_key = (request.GET.get("vehicle") or "").strip()
    if vehicle_key and (not make or not model):
        identity = repo().model_identity(vehicle_key)
        if identity:
            make, model = identity["make"], identity["model"]
    if not make or not model:
        raise Http404
    year_raw = request.GET.get("year")
    year = int(year_raw) if year_raw and year_raw.isdigit() else None
    country = (request.GET.get("country") or "").strip() or None
    try:
        alpha = ForecastSettings(alpha=request.GET.get("alpha", 0.35)).alpha
    except ValidationError:
        alpha = 0.35
    data = analytics().model(make, model, year, country, alpha)
    if not data:
        raise Http404
    data.update({"selected_year": year, "selected_country": country, "alpha": alpha, "added": request.GET.get("added") == "1"})
    return render(request, "web/vehicle.html", data)


def add_purchase(request):
    values: dict[str, Any] = {"purchase_date": date.today().isoformat(), "currency_code": "USD"}
    errors: list[str] = []
    if request.method == "POST":
        values = request.POST.dict()
        try:
            purchase = PurchaseInput.model_validate(values)
            PurchaseService(settings.AUTOATLAS_DB).add(purchase)
            query = urlencode({"make": purchase.make, "model": purchase.model, "year": purchase.model_year, "country": purchase.country_code, "added": 1})
            return redirect(reverse("web:vehicle") + "?" + query)
        except ValidationError as exc:
            errors = [f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in exc.errors()]
        except ValueError as exc:
            errors = [str(exc)]
    return render(request, "web/add_purchase.html", {"values": values, "errors": errors})


def data_management(request):
    repository = repo()
    inventory = repository.schema_inventory()
    descriptions = dict(TABLES)
    for table in inventory["tables"]:
        table["description"] = descriptions.get(table["name"], "")
    return render(request, "web/data_management.html", {
        "audit": repository.ingestion_audit(),
        "schema": inventory,
        "sources": repository.source_summary(),
        "record_types": RECORD_TYPES,
        "query_docs": QUERIES,
        "index_docs": INDEXES,
        "query_plans": repository.query_plans()
    })


def health(request):
    return JsonResponse({"status": "ok", "observations": repo().overview()["observations"]})
