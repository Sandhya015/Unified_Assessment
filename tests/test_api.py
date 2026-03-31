from fastapi.testclient import TestClient

from app.main import app


def test_health():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_summary(client: TestClient):
    r = client.get("/api/v1/vehicles/summary")
    assert r.status_code == 200
    data = r.json()
    assert data["total_vehicles"] == 4
    assert data["by_vehicle_type"]["BEV"] == 3
    assert data["by_vehicle_type"]["PHEV"] == 1
    assert data["cafv_eligible_count"] >= 1
    assert data["cafv_ineligible_count"] >= 1


def test_county_pagination(client: TestClient):
    r = client.get("/api/v1/vehicles/county/King?page=1&page_size=1&sort_by=make&sort_order=asc")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 2
    assert len(data["items"]) == 1


def test_county_model_year_filter(client: TestClient):
    r = client.get("/api/v1/vehicles/county/king?model_year=2021")
    assert r.status_code == 200
    assert r.json()["total"] == 1


def test_make_models(client: TestClient):
    r = client.get("/api/v1/vehicles/make/tesla/models")
    assert r.status_code == 200
    data = r.json()
    assert data["most_popular_model"] in ("MODEL 3", "MODEL Y")
    assert len(data["models"]) == 2


def test_make_models_404(client: TestClient):
    r = client.get("/api/v1/vehicles/make/NO_SUCH_MAKE/models")
    assert r.status_code == 404


def test_analyze_group_by_make(client: TestClient):
    body = {
        "filters": {"makes": ["TESLA"], "model_years": {"start": 2019, "end": 2022}},
        "group_by": "model_year",
    }
    r = client.post("/api/v1/vehicles/analyze", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["group_by"] == "model_year"
    years = {row["group_key"]: row["count"] for row in data["results"]}
    assert years.get(2020) == 1
    assert years.get(2021) == 1


def test_trends(client: TestClient):
    r = client.get("/api/v1/vehicles/trends")
    assert r.status_code == 200
    rows = r.json()["by_model_year"]
    assert len(rows) >= 1
    y2021 = next(x for x in rows if x["model_year"] == 2021)
    assert y2021["vehicle_count"] >= 1
