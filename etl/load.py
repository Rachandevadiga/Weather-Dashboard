"""
WeatherPulse - Data Loading Module (L in ETL)
Loads transformed weather DataFrame into:
1. PostgreSQL (Primary production database: table 'weather_daily')
2. SQLite (Local backup / offline fallback database: data/weather.db, table 'weather')
3. Cleaned CSV (Direct import source for Power BI Desktop: data/cleaned/weather_clean.csv)
"""

import logging
import os
import sys
from pathlib import Path
import sqlite3
from typing import Optional

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
DATA_DIR = BASE_DIR / "data"
CLEANED_DIR = DATA_DIR / "cleaned"
SQLITE_DB_PATH = DATA_DIR / "weather.db"
CLEANED_CSV_PATH = CLEANED_DIR / "weather_clean.csv"

# PostgreSQL connection configurations (configurable via environment variables)
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("PG_PORT", 5432))
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")
PG_DATABASE = os.getenv("PG_DATABASE", "weather_db")


def load_to_sqlite(df: pd.DataFrame, db_path: Path = SQLITE_DB_PATH, table_name: str = "weather") -> int:
    """
    Saves DataFrame to local SQLite database as a backup / local cache.
    Uses Python's built-in sqlite3 and pandas to_sql.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    logging.info(f"Loading data into SQLite backup ({db_path.name})...")

    conn = sqlite3.connect(db_path)
    try:
        df.to_sql(table_name, conn, if_exists="replace", index=False)
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
    finally:
        conn.close()

    logging.info(f"Successfully loaded {count} rows into SQLite table '{table_name}'.")
    return count


def load_to_postgres(
    df: pd.DataFrame,
    table_name: str = "weather_daily",
    host: str = PG_HOST,
    port: int = PG_PORT,
    user: str = PG_USER,
    password: str = PG_PASSWORD,
    dbname: str = PG_DATABASE,
) -> Optional[int]:
    """
    Saves DataFrame to PostgreSQL as the primary relational analytics database.
    Creates schema if needed, replaces table content, and inserts rows in bulk.
    """
    logging.info(f"Connecting to PostgreSQL ({host}:{port}/{dbname} as '{user}')...")

    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            dbname=dbname,
            connect_timeout=5,
        )
        conn.autocommit = True
    except Exception as e:
        logging.warning(f"Could not connect to PostgreSQL: {e}")
        logging.warning("Proceeding with SQLite and CSV fallbacks.")
        return None

    try:
        with conn.cursor() as cur:
            # 1. Create table schema
            create_table_sql = f"""
            DROP TABLE IF EXISTS {table_name};
            CREATE TABLE {table_name} (
                id SERIAL PRIMARY KEY,
                city VARCHAR(50) NOT NULL,
                date DATE NOT NULL,
                latitude NUMERIC(8, 4),
                longitude NUMERIC(8, 4),
                elevation NUMERIC(8, 2),
                temperature_max NUMERIC(5, 2),
                temperature_min NUMERIC(5, 2),
                precipitation NUMERIC(6, 2),
                wind_speed_max NUMERIC(6, 2),
                year INT,
                month INT,
                day INT,
                day_name VARCHAR(15),
                temp_range NUMERIC(5, 2),
                temperature_mean NUMERIC(5, 2),
                feels_like_category VARCHAR(10),
                is_rainy_day BOOLEAN,
                rolling_7d_avg_temp NUMERIC(5, 2),
                season VARCHAR(15),
                heatwave_flag BOOLEAN,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_city_date ON {table_name} (city, date);
            """
            cur.execute(create_table_sql)

            # 2. Prepare columns and tuples for fast bulk insert
            columns = [
                "city", "date", "latitude", "longitude", "elevation",
                "temperature_max", "temperature_min", "precipitation", "wind_speed_max",
                "year", "month", "day", "day_name",
                "temp_range", "temperature_mean", "feels_like_category", "is_rainy_day",
                "rolling_7d_avg_temp", "season", "heatwave_flag"
            ]

            insert_sql = f"""
            INSERT INTO {table_name} ({', '.join(columns)})
            VALUES %s
            """

            # Convert rows to list of tuples
            records = [tuple(row) for row in df[columns].to_numpy()]
            execute_values(cur, insert_sql, records, page_size=1000)

            cur.execute(f"SELECT COUNT(*) FROM {table_name};")
            inserted_count = cur.fetchone()[0]

            logging.info(f"Successfully loaded {inserted_count} rows into PostgreSQL table '{table_name}'.")
            return inserted_count

    except Exception as e:
        logging.error(f"Failed to load data into PostgreSQL: {e}")
        return None
    finally:
        conn.close()


def export_to_csv(df: pd.DataFrame, csv_path: Path = CLEANED_CSV_PATH) -> Path:
    """
    Exports transformed DataFrame to CSV for Power BI Desktop ingestion.
    """
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8")
    logging.info(f"Exported clean CSV ({len(df)} rows) -> {csv_path}")
    return csv_path


def run_load(df: Optional[pd.DataFrame] = None) -> dict:
    """
    Orchestrates loading into PostgreSQL, SQLite, and CSV.
    If df is not provided, calls etl.transform.run_transformation().
    """
    if df is None:
        from etl.transform import run_transformation
        logging.info("No DataFrame provided. Running transform step first...")
        df = run_transformation()

    logging.info("=" * 60)
    logging.info("Starting WeatherPulse Loading Phase (PostgreSQL + SQLite + CSV)")
    logging.info(f"Total records to load: {len(df)}")
    logging.info("=" * 60)

    # 1. Load into PostgreSQL (Primary)
    pg_count = load_to_postgres(df)

    # 2. Load into SQLite (Backup / Fallback)
    sqlite_count = load_to_sqlite(df)

    # 3. Export to CSV (Power BI Source)
    csv_file = export_to_csv(df)

    logging.info("=" * 60)
    logging.info("Loading Phase Summary:")
    logging.info(f"  - PostgreSQL: {'✅ ' + str(pg_count) + ' rows' if pg_count else '⚠️ Failed / Skipped'}")
    logging.info(f"  - SQLite:     ✅ {sqlite_count} rows ({SQLITE_DB_PATH.name})")
    logging.info(f"  - Clean CSV:  ✅ {len(df)} rows ({csv_file.name})")
    logging.info("=" * 60)

    return {
        "postgres_rows": pg_count,
        "sqlite_rows": sqlite_count,
        "csv_path": str(csv_file),
    }


if __name__ == "__main__":
    run_load()
