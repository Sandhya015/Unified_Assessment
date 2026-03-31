"""Map Washington EV dataset column names to stable MongoDB field names."""

# Original header -> snake_case document field
COLUMN_RENAME: dict[str, str] = {
    "VIN (1-10)": "vin_prefix",
    "County": "county",
    "City": "city",
    "State": "state",
    "Postal Code": "postal_code",
    "Model Year": "model_year",
    "Make": "make",
    "Model": "model",
    "Electric Vehicle Type": "electric_vehicle_type",
    "Clean Alternative Fuel Vehicle (CAFV) Eligibility": "cafv_eligibility",
    "Electric Range": "electric_range",
    "Legislative District": "legislative_district",
    "DOL Vehicle ID": "dol_vehicle_id",
    "Vehicle Location": "vehicle_location",
    "Electric Utility": "electric_utility",
    "2020 Census Tract": "census_tract_2020",
}

REQUIRED_FIELDS = ("county", "make", "model", "model_year", "electric_vehicle_type", "dol_vehicle_id")
