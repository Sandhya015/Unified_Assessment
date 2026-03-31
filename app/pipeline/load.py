from __future__ import annotations

import io
import logging
import re
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd
from pymongo import UpdateOne
from pymongo.collection import Collection

from app.pipeline.columns import COLUMN_RENAME, REQUIRED_FIELDS
from app.pipeline.validate import summarize_validation_failures, validate_record

logger = logging.getLogger(__name__)

# Smaller chunks are gentler on Atlas (e.g. M0) during large bulk upserts.
CHUNK_SIZE = 2000

S3_RE = re.compile(r"^s3://([^/]+)/(.+)$")


def _read_dataframe(path: str) -> pd.DataFrame:
    """Load CSV or Excel from local path or s3://bucket/key."""
    if path.startswith("s3://"):
        return _read_dataframe_s3(path)
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    suffix = p.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(p, low_memory=False)
    if suffix in (".xlsx", ".xls"):
        return pd.read_excel(p)
    raise ValueError(f"Unsupported file type: {suffix} (use .csv or .xlsx)")


def _read_dataframe_s3(s3_uri: str) -> pd.DataFrame:
    try:
        import boto3
    except ImportError as e:
        raise RuntimeError("boto3 is required for s3:// paths. pip install boto3") from e
    m = S3_RE.match(s3_uri)
    if not m:
        raise ValueError(f"Invalid S3 URI: {s3_uri}")
    bucket, key = m.group(1), m.group(2)
    client = boto3.client("s3")
    obj = client.get_object(Bucket=bucket, Key=key)
    body = obj["Body"].read()
    suffix = Path(key).suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(io.BytesIO(body), low_memory=False)
    if suffix in (".xlsx", ".xls"):
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
            tmp.write(body)
            tmp.flush()
            return pd.read_excel(tmp.name)
    raise ValueError(f"S3 object must be .csv or .xlsx, got: {key}")


def _dataframe_to_docs(df: pd.DataFrame) -> list[dict[str, Any]]:
    df = df.rename(columns=COLUMN_RENAME)
    missing_cols = set(COLUMN_RENAME.values()) - set(df.columns)
    if missing_cols:
        raise ValueError(f"CSV missing expected columns after rename: {sorted(missing_cols)}")
    records = df.to_dict(orient="records")
    out: list[dict[str, Any]] = []
    for raw in records:
        doc: dict[str, Any] = {}
        for k, v in raw.items():
            if pd.isna(v):
                doc[k] = None
            elif k in ("model_year", "postal_code", "legislative_district", "dol_vehicle_id", "census_tract_2020"):
                try:
                    doc[k] = int(v) if v is not None else None
                except (TypeError, ValueError):
                    doc[k] = v
            elif k == "electric_range":
                try:
                    doc[k] = float(v) if v is not None else None
                except (TypeError, ValueError):
                    doc[k] = v
            elif isinstance(v, str):
                doc[k] = v.strip() if v.strip() else None
            else:
                doc[k] = v
        out.append(doc)
    return out


def ensure_vehicle_indexes(collection: Collection) -> None:
    """Indexes aligned with Phase 2 filters, sorts, and aggregations."""
    collection.create_index([("dol_vehicle_id", 1)], unique=True, name="uniq_dol_vehicle_id")
    collection.create_index([("county", 1)], name="idx_county")
    collection.create_index([("make", 1)], name="idx_make")
    collection.create_index([("model_year", 1)], name="idx_model_year")
    collection.create_index([("electric_vehicle_type", 1)], name="idx_ev_type")
    collection.create_index([("electric_range", 1)], name="idx_range")
    collection.create_index([("cafv_eligibility", 1)], name="idx_cafv")
    collection.create_index([("county", 1), ("model_year", 1)], name="idx_county_model_year")
    collection.create_index([("make", 1), ("model", 1)], name="idx_make_model")
    logger.info("Ensured indexes on %s", collection.name)


def load_ev_data_from_path(
    path: str,
    collection: Collection,
    *,
    recreate_indexes: bool = True,
) -> dict[str, int]:
    """
    Read EV data from local or s3 path, validate rows, upsert into MongoDB.

    Returns stats: inserted/updated counts are approximated via bulk result;
    we use upsert on dol_vehicle_id so re-runs are idempotent.
    """
    logger.info("Loading data from %s", path)
    df = _read_dataframe(path)
    docs = _dataframe_to_docs(df)
    valid: list[dict[str, Any]] = []
    invalid = 0
    sample_err: list[str] = []
    for doc in docs:
        errs = validate_record(doc)
        if errs:
            invalid += 1
            if len(sample_err) < 15:
                sample_err.extend(errs[:3])
        else:
            valid.append(doc)

    summarize_validation_failures(sample_err, invalid)
    if not valid:
        raise RuntimeError("No valid rows to load after validation")

    total_upserted = 0
    n_chunks = (len(valid) + CHUNK_SIZE - 1) // CHUNK_SIZE
    for i in range(0, len(valid), CHUNK_SIZE):
        chunk = valid[i : i + CHUNK_SIZE]
        chunk_idx = i // CHUNK_SIZE + 1
        logger.info("Bulk upsert chunk %s/%s (%s rows)", chunk_idx, n_chunks, len(chunk))
        ops = [
            UpdateOne(
                {"dol_vehicle_id": d["dol_vehicle_id"]},
                {"$set": d},
                upsert=True,
            )
            for d in chunk
        ]
        result = collection.bulk_write(ops, ordered=False)
        total_upserted += result.upserted_count + result.modified_count + result.matched_count

    if recreate_indexes:
        ensure_vehicle_indexes(collection)

    logger.info(
        "Load complete: valid=%s invalid=%s bulk_ack=%s",
        len(valid),
        invalid,
        total_upserted,
    )
    return {"rows_read": len(docs), "rows_valid": len(valid), "rows_invalid": invalid}
