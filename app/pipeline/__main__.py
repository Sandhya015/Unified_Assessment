"""
Run: python -m app.pipeline

Loads EV_DATA_PATH (from .env or env) into MongoDB.
"""

import logging
import sys

from app.config import get_settings
from app.database import get_vehicles_collection
from app.pipeline.load import load_ev_data_from_path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    path = settings.ev_data_path
    if len(sys.argv) > 1:
        path = sys.argv[1]
    coll = get_vehicles_collection()
    stats = load_ev_data_from_path(path, coll)
    logger.info("Pipeline stats: %s", stats)


if __name__ == "__main__":
    main()
