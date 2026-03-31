from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class SummaryResponse(BaseModel):
    total_vehicles: int
    by_vehicle_type: dict[str, int]
    top_makes: list[dict[str, Any]]
    average_electric_range: float
    cafv_eligible_count: int
    cafv_ineligible_count: int


class VehicleListItem(BaseModel):
    vin_prefix: Optional[str] = None
    county: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[int] = None
    model_year: Optional[int] = None
    make: Optional[str] = None
    model: Optional[str] = None
    electric_vehicle_type: Optional[str] = None
    cafv_eligibility: Optional[str] = None
    electric_range: Optional[float] = None
    dol_vehicle_id: Optional[int] = None


class CountyVehiclesResponse(BaseModel):
    county: str
    page: int
    page_size: int
    total: int
    items: list[VehicleListItem]


class MakeModelStat(BaseModel):
    model: str
    count: int
    average_electric_range: float


class MakeModelsResponse(BaseModel):
    make: str
    models: list[MakeModelStat]
    most_popular_model: str
    most_popular_count: int


class AnalyzeFilters(BaseModel):
    makes: Optional[list[str]] = None
    model_years: Optional[dict[str, int]] = None
    min_electric_range: Optional[float] = None

    @field_validator("model_years")
    @classmethod
    def years_shape(cls, v: Optional[dict[str, int]]) -> Optional[dict[str, int]]:
        if v is None:
            return v
        if "start" not in v or "end" not in v:
            raise ValueError("model_years must include start and end")
        if v["start"] > v["end"]:
            raise ValueError("model_years.start must be <= end")
        return v


class AnalyzeRequest(BaseModel):
    filters: AnalyzeFilters = Field(default_factory=AnalyzeFilters)
    group_by: Literal["county", "make", "model_year", "vehicle_type"]


class GroupAnalyzeRow(BaseModel):
    group_key: str | int
    count: int
    average_electric_range: float
    most_common_make: str
    most_common_model: str
    most_common_count: int


class AnalyzeResponse(BaseModel):
    group_by: str
    results: list[GroupAnalyzeRow]


class TrendYearRow(BaseModel):
    model_year: int
    vehicle_count: int
    average_electric_range: float
    bev_count: int
    phev_count: int
    bev_phev_ratio: Optional[float] = None


class TrendsResponse(BaseModel):
    by_model_year: list[TrendYearRow]
