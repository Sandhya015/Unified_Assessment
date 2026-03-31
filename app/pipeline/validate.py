import logging
from typing import Any

from app.pipeline.columns import REQUIRED_FIELDS

logger = logging.getLogger(__name__)

MIN_MODEL_YEAR = 1990
MAX_MODEL_YEAR = 2035


def validate_record(doc: dict[str, Any]) -> list[str]:
    """Return a list of human-readable validation errors; empty means OK."""
    errors: list[str] = []

    for field in REQUIRED_FIELDS:
        val = doc.get(field)
        if val is None or (isinstance(val, float) and str(val) == "nan"):
            errors.append(f"missing_required:{field}")
        elif field != "dol_vehicle_id" and isinstance(val, str) and not val.strip():
            errors.append(f"empty_string:{field}")

    my = doc.get("model_year")
    if my is not None and not (isinstance(my, float) and str(my) == "nan"):
        try:
            y = int(my)
            if y < MIN_MODEL_YEAR or y > MAX_MODEL_YEAR:
                errors.append(f"model_year_out_of_range:{y}")
        except (TypeError, ValueError):
            errors.append("model_year_not_int")

    er = doc.get("electric_range")
    if er is not None and not (isinstance(er, float) and str(er) == "nan"):
        try:
            r = float(er)
            if r < 0:
                errors.append("electric_range_negative")
        except (TypeError, ValueError):
            errors.append("electric_range_not_numeric")

    return errors


def summarize_validation_failures(sample_errors: list[str], total_invalid: int) -> None:
    if total_invalid:
        logger.warning("Dropped %s invalid rows; sample issues: %s", total_invalid, sample_errors[:10])
