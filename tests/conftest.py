import mongomock
import pytest
from fastapi.testclient import TestClient

from app.database import get_vehicles_collection
from app.main import app


def _sample_docs():
    return [
        {
            "vin_prefix": "A",
            "county": "King",
            "city": "Seattle",
            "state": "WA",
            "postal_code": 98101,
            "model_year": 2021,
            "make": "TESLA",
            "model": "MODEL 3",
            "electric_vehicle_type": "Battery Electric Vehicle (BEV)",
            "cafv_eligibility": "Clean Alternative Fuel Vehicle Eligible",
            "electric_range": 250.0,
            "legislative_district": 1,
            "dol_vehicle_id": 1001,
            "vehicle_location": None,
            "electric_utility": "PSE",
            "census_tract_2020": 1,
        },
        {
            "vin_prefix": "B",
            "county": "King",
            "city": "Bellevue",
            "state": "WA",
            "postal_code": 98004,
            "model_year": 2020,
            "make": "TESLA",
            "model": "MODEL Y",
            "electric_vehicle_type": "Battery Electric Vehicle (BEV)",
            "cafv_eligibility": "Not eligible due to low battery range",
            "electric_range": 50.0,
            "legislative_district": 2,
            "dol_vehicle_id": 1002,
            "vehicle_location": None,
            "electric_utility": "PSE",
            "census_tract_2020": 2,
        },
        {
            "vin_prefix": "C",
            "county": "Pierce",
            "city": "Tacoma",
            "state": "WA",
            "postal_code": 98402,
            "model_year": 2019,
            "make": "CHEVROLET",
            "model": "BOLT EV",
            "electric_vehicle_type": "Battery Electric Vehicle (BEV)",
            "cafv_eligibility": "Clean Alternative Fuel Vehicle Eligible",
            "electric_range": 200.0,
            "legislative_district": 3,
            "dol_vehicle_id": 1003,
            "vehicle_location": None,
            "electric_utility": "TACOMA",
            "census_tract_2020": 3,
        },
        {
            "vin_prefix": "D",
            "county": "Pierce",
            "city": "Tacoma",
            "state": "WA",
            "postal_code": 98402,
            "model_year": 2021,
            "make": "TOYOTA",
            "model": "PRIUS PRIME",
            "electric_vehicle_type": "Plug-in Hybrid Electric Vehicle (PHEV)",
            "cafv_eligibility": "Clean Alternative Fuel Vehicle Eligible",
            "electric_range": 25.0,
            "legislative_district": 3,
            "dol_vehicle_id": 1004,
            "vehicle_location": None,
            "electric_utility": "TACOMA",
            "census_tract_2020": 3,
        },
    ]


@pytest.fixture
def test_collection():
    client = mongomock.MongoClient()
    coll = client["test_ev"]["vehicles"]
    coll.insert_many(_sample_docs())

    def _override():
        return coll

    app.dependency_overrides[get_vehicles_collection] = _override
    yield coll
    app.dependency_overrides.clear()


@pytest.fixture
def client(test_collection):
    return TestClient(app)
