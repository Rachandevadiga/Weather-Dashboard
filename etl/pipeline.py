"""
WeatherPulse - Master ETL Pipeline Orchestrator
Executes Extract -> Transform -> Load in sequence.

Usage:
    python etl/pipeline.py
"""

import logging
import sys
import time
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from etl.extract import run_extraction
from etl.transform import run_transformation
from etl.load import run_load

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


def run_pipeline() -> dict:
    """
    Executes the entire ETL pipeline:
    1. Extract: Pulls raw JSON from Open-Meteo API -> data/raw/
    2. Transform: Cleans & engineers features with Pandas & NumPy
    3. Load: Saves to PostgreSQL (primary), SQLite (backup), and CSV (Power BI)
    """
    start_time = time.time()
    logging.info("=" * 70)
    logging.info("🚀 STARTING WEATHERPULSE END-TO-END ETL PIPELINE")
    logging.info("=" * 70)

    # Step 1: Extract
    logging.info("\n>>> [1/3] EXTRACTION PHASE <<<")
    raw_files = run_extraction()

    # Step 2: Transform
    logging.info("\n>>> [2/3] TRANSFORMATION PHASE <<<")
    df_transformed = run_transformation()

    # Step 3: Load
    logging.info("\n>>> [3/3] LOADING PHASE <<<")
    load_summary = run_load(df_transformed)

    total_time = round(time.time() - start_time, 2)
    logging.info("=" * 70)
    logging.info(f"🎉 PIPELINE COMPLETED IN {total_time}s")
    logging.info(f"Cities extracted:   {len(raw_files)}")
    logging.info(f"Records processed:  {len(df_transformed)}")
    logging.info(f"PostgreSQL target:  {load_summary['postgres_rows']} rows (table: weather_daily)")
    logging.info(f"SQLite backup:      {load_summary['sqlite_rows']} rows (table: weather)")
    logging.info(f"Power BI CSV source:{load_summary['csv_path']}")
    logging.info("=" * 70)

    return {
        "raw_files": raw_files,
        "records": len(df_transformed),
        "load_summary": load_summary,
        "duration_seconds": total_time,
    }


if __name__ == "__main__":
    run_pipeline()
