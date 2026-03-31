from __future__ import annotations

import re
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.collection import Collection

from app.database import get_vehicles_collection
from app.schemas.vehicle import (
    AnalyzeRequest,
    AnalyzeResponse,
    CountyVehiclesResponse,
    GroupAnalyzeRow,
    MakeModelsResponse,
    MakeModelStat,
    SummaryResponse,
    TrendYearRow,
    TrendsResponse,
    VehicleListItem,
)

router = APIRouter(prefix="/vehicles", tags=["vehicles"])

SortField = Literal["model_year", "make", "model"]

CountyDep = Annotated[Collection, Depends(get_vehicles_collection)]


def _make_regex_exact(value: str) -> re.Pattern:
    return re.compile(f"^{re.escape(value.strip())}$", re.IGNORECASE)


@router.get("/summary", response_model=SummaryResponse)
def vehicles_summary(coll: CountyDep) -> SummaryResponse:
    """Dataset-wide aggregates (uses indexed fields + single aggregation)."""
    pipeline = [
        {
            "$facet": {
                "total": [{"$count": "n"}],
                "avg_range": [{"$group": {"_id": None, "v": {"$avg": "$electric_range"}}}],
                "by_type": [
                    {
                        "$group": {
                            "_id": {
                                "$cond": [
                                    {
                                        "$regexMatch": {
                                            "input": "$electric_vehicle_type",
                                            "regex": "BEV",
                                            "options": "i",
                                        }
                                    },
                                    "BEV",
                                    {
                                        "$cond": [
                                            {
                                                "$regexMatch": {
                                                    "input": "$electric_vehicle_type",
                                                    "regex": "PHEV",
                                                    "options": "i",
                                                }
                                            },
                                            "PHEV",
                                            "Other",
                                        ]
                                    },
                                ]
                            },
                            "c": {"$sum": 1},
                        }
                    }
                ],
                "top_makes": [
                    {"$group": {"_id": "$make", "c": {"$sum": 1}}},
                    {"$sort": {"c": -1}},
                    {"$limit": 10},
                ],
                "cafv": [
                    {
                        "$group": {
                            "_id": {
                                "$cond": [
                                    {
                                        "$regexMatch": {
                                            "input": "$cafv_eligibility",
                                            "regex": "not eligible",
                                            "options": "i",
                                        }
                                    },
                                    "ineligible",
                                    {
                                        "$cond": [
                                            {
                                                "$regexMatch": {
                                                    "input": "$cafv_eligibility",
                                                    "regex": "eligible",
                                                    "options": "i",
                                                }
                                            },
                                            "eligible",
                                            "unknown",
                                        ]
                                    },
                                ]
                            },
                            "c": {"$sum": 1},
                        }
                    }
                ],
            }
        }
    ]
    row = next(coll.aggregate(pipeline), None)
    if not row:
        raise HTTPException(status_code=503, detail="Unable to read vehicle collection")

    total = int(row["total"][0]["n"]) if row["total"] else 0
    avg = float(row["avg_range"][0]["v"] or 0) if row["avg_range"] else 0.0
    by_type = {str(x["_id"]): int(x["c"]) for x in row["by_type"]}
    top_makes = [{"make": x["_id"], "count": int(x["c"])} for x in row["top_makes"] if x["_id"]]

    cafv_eligible = cafv_ineligible = 0
    for x in row["cafv"]:
        key = str(x["_id"])
        c = int(x["c"])
        if key == "eligible":
            cafv_eligible = c
        elif key == "ineligible":
            cafv_ineligible = c

    return SummaryResponse(
        total_vehicles=total,
        by_vehicle_type=by_type,
        top_makes=top_makes,
        average_electric_range=round(avg, 4),
        cafv_eligible_count=cafv_eligible,
        cafv_ineligible_count=cafv_ineligible,
    )


@router.get("/county/{county_name}", response_model=CountyVehiclesResponse)
def vehicles_by_county(
    county_name: str,
    coll: CountyDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    model_year: Optional[int] = None,
    sort_by: SortField = "model_year",
    sort_order: Literal["asc", "desc"] = "desc",
) -> CountyVehiclesResponse:
    """Paginated county listing; optional model_year filter; sort uses indexes when possible."""
    query: dict = {"county": _make_regex_exact(county_name)}
    if model_year is not None:
        query["model_year"] = model_year

    total = coll.count_documents(query)
    sort_dir = -1 if sort_order == "desc" else 1
    cursor = (
        coll.find(query)
        .sort(sort_by, sort_dir)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for doc in cursor:
        doc.pop("_id", None)
        items.append(VehicleListItem(**doc))
    return CountyVehiclesResponse(
        county=county_name.strip(),
        page=page,
        page_size=page_size,
        total=total,
        items=items,
    )


@router.get("/make/{make}/models", response_model=MakeModelsResponse)
def models_for_make(make: str, coll: CountyDep) -> MakeModelsResponse:
    """Per-model stats for one manufacturer (case-insensitive make match)."""
    match = {"make": _make_regex_exact(make)}
    pipeline = [
        {"$match": match},
        {
            "$group": {
                "_id": "$model",
                "count": {"$sum": 1},
                "average_electric_range": {"$avg": "$electric_range"},
            }
        },
        {"$sort": {"count": -1}},
    ]
    rows = list(coll.aggregate(pipeline))
    if not rows:
        raise HTTPException(status_code=404, detail=f"No vehicles found for make '{make}'")

    models = [
        MakeModelStat(
            model=str(r["_id"]),
            count=int(r["count"]),
            average_electric_range=round(float(r["average_electric_range"] or 0), 4),
        )
        for r in rows
        if r["_id"] is not None
    ]
    top = models[0]
    return MakeModelsResponse(
        make=make.strip(),
        models=models,
        most_popular_model=top.model,
        most_popular_count=top.count,
    )


def _analyze_match(filters) -> dict:
    parts: list[dict] = []
    if filters.makes:
        parts.append({"$or": [{"make": _make_regex_exact(m)} for m in filters.makes]})
    if filters.model_years:
        start = int(filters.model_years["start"])
        end = int(filters.model_years["end"])
        parts.append({"model_year": {"$gte": start, "$lte": end}})
    if filters.min_electric_range is not None:
        parts.append({"electric_range": {"$gte": float(filters.min_electric_range)}})
    if not parts:
        return {}
    if len(parts) == 1:
        return parts[0]
    return {"$and": parts}


GROUP_EXPR = {
    "county": "$county",
    "make": "$make",
    "model_year": "$model_year",
    "vehicle_type": "$electric_vehicle_type",
}


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_vehicles(body: AnalyzeRequest, coll: CountyDep) -> AnalyzeResponse:
    """Filtered aggregation with group-by and per-group dominant make/model."""
    gkey = body.group_by
    gexpr = GROUP_EXPR[gkey]
    base_match = _analyze_match(body.filters)

    stats_pipeline = []
    if base_match:
        stats_pipeline.append({"$match": base_match})
    stats_pipeline.append(
        {
            "$group": {
                "_id": gexpr,
                "count": {"$sum": 1},
                "average_electric_range": {"$avg": "$electric_range"},
            }
        }
    )
    stats = {row["_id"]: row for row in coll.aggregate(stats_pipeline)}

    top_pipeline = []
    if base_match:
        top_pipeline.append({"$match": base_match})
    top_pipeline.extend(
        [
            {"$group": {"_id": {"g": gexpr, "make": "$make", "model": "$model"}, "pair_count": {"$sum": 1}}},
            {"$sort": {"pair_count": -1}},
            {
                "$group": {
                    "_id": "$_id.g",
                    "top_make": {"$first": "$_id.make"},
                    "top_model": {"$first": "$_id.model"},
                    "top_count": {"$first": "$pair_count"},
                }
            },
        ]
    )
    tops = {row["_id"]: row for row in coll.aggregate(top_pipeline)}

    results: list[GroupAnalyzeRow] = []
    for key, s in sorted(stats.items(), key=lambda kv: (kv[0] is None, str(kv[0]))):
        t = tops.get(key, {})
        results.append(
            GroupAnalyzeRow(
                group_key=key if key is not None else "null",
                count=int(s["count"]),
                average_electric_range=round(float(s["average_electric_range"] or 0), 4),
                most_common_make=str(t.get("top_make") or ""),
                most_common_model=str(t.get("top_model") or ""),
                most_common_count=int(t.get("top_count") or 0),
            )
        )
    return AnalyzeResponse(group_by=gkey, results=results)


@router.get("/trends", response_model=TrendsResponse)
def vehicle_trends(coll: CountyDep) -> TrendsResponse:
    """Time trends by model year (full collection scan grouped by indexed model_year)."""
    pipeline = [
        {
            "$group": {
                "_id": "$model_year",
                "vehicle_count": {"$sum": 1},
                "average_electric_range": {"$avg": "$electric_range"},
                "bev_count": {
                    "$sum": {
                        "$cond": [
                            {
                                "$regexMatch": {
                                    "input": "$electric_vehicle_type",
                                    "regex": "BEV",
                                    "options": "i",
                                }
                            },
                            1,
                            0,
                        ]
                    }
                },
                "phev_count": {
                    "$sum": {
                        "$cond": [
                            {
                                "$regexMatch": {
                                    "input": "$electric_vehicle_type",
                                    "regex": "PHEV",
                                    "options": "i",
                                }
                            },
                            1,
                            0,
                        ]
                    }
                },
            }
        },
        {"$sort": {"_id": 1}},
    ]
    out: list[TrendYearRow] = []
    for r in coll.aggregate(pipeline):
        my = r["_id"]
        if my is None:
            continue
        bev = int(r["bev_count"])
        phev = int(r["phev_count"])
        ratio = (bev / phev) if phev > 0 else None
        out.append(
            TrendYearRow(
                model_year=int(my),
                vehicle_count=int(r["vehicle_count"]),
                average_electric_range=round(float(r["average_electric_range"] or 0), 4),
                bev_count=bev,
                phev_count=phev,
                bev_phev_ratio=round(ratio, 4) if ratio is not None else None,
            )
        )
    return TrendsResponse(by_model_year=out)
