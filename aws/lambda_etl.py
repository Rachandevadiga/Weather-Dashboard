"""
WeatherPulse - AWS Lambda ETL Function
Serverless version of the ETL pipeline that runs inside AWS Lambda.

🧠 What is AWS Lambda?
    Lambda is "serverless computing" — you give AWS a function, and AWS runs it
    for you whenever triggered. You don't manage any servers. You only pay for
    the milliseconds your function actually runs (and the first 1 million
    invocations per month are FREE on the Free Tier).

    This Lambda function:
    1. Calls the Open-Meteo API to fetch fresh weather data for all 5 cities
    2. Transforms data with Pandas + NumPy (same logic as local ETL)
    3. Saves the cleaned CSV and SQLite DB to your S3 bucket
    4. Returns a summary of what was processed

    Trigger options:
    - Manual invocation from the AWS Console (for testing)
    - Scheduled via Amazon EventBridge (e.g., run daily at 6 AM IST)
    - API Gateway trigger (run ETL via an HTTP call)

Deployment:
    This function is packaged as a Lambda Layer with its dependencies.
    See deploy_notes.md for the full packaging + deployment guide.
"""

import json
import io
import logging
import os
import sqlite3
import tempfile
from datetime import datetime
from typing import Any, Dict, List

import boto3
import numpy as np
import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# S3 Configuration (set via Lambda Environment Variables in AWS Console)
S3_BUCKET = os.environ.get("S3_BUCKET_NAME", "weatherpulse-data-demo")
S3_REGION = os.environ.get("AWS_REGION", "ap-south-1")

# Open-Meteo Configuration
ARCHIVE_API_URL = "https://archive-api.open-meteo.com/v1/archive"
START_DATE = "2024-01-01"
END_DATE = "2024-12-31"

DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "wind_speed_10m_max",
]

CITIES: Dict[str, Dict[str, float]] = {
    "Bangalore": {"lat": 12.9716, "lon": 77.5946},
    "Chennai":   {"lat": 13.0827, "lon": 80.2707},
    "Mumbai":    {"lat": 19.0760, "lon": 72.8777},
    "Delhi":     {"lat": 28.6139, "lon": 77.2090},
    "Hyderabad": {"lat": 17.3850, "lon": 78.4867},
}


# ---------------------------------------------------------------------------
# EXTRACT: Fetch weather data from Open-Meteo API
# ---------------------------------------------------------------------------

def extract_city(city: str, lat: float, lon: float) -> Dict[str, Any]:
    """Fetches 1 year of daily weather data for a single city."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": DAILY_VARIABLES,
        "timezone": "auto",
    }
    logger.info(f"Extracting data for {city} ({lat}, {lon})...")
    response = requests.get(ARCHIVE_API_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def extract_all_cities() -> Dict[str, Dict]:
    """Fetches data for all configured cities. Returns dict of city → raw JSON."""
    raw_data = {}
    for city, coords in CITIES.items():
        raw_data[city] = extract_city(city, coords["lat"], coords["lon"])
    return raw_data


# ---------------------------------------------------------------------------
# TRANSFORM: Clean and engineer features (mirrors local transform.py)
# ---------------------------------------------------------------------------

def determine_season(month: int, latitude: float) -> str:
    """Determines season based on month and hemisphere."""
    if latitude >= 0:
        if month in [12, 1, 2]:
            return "Winter"
        elif month in [3, 4, 5]:
            return "Spring"
        elif month in [6, 7, 8]:
            return "Summer"
        else:
            return "Autumn"
    else:
        if month in [12, 1, 2]:
            return "Summer"
        elif month in [3, 4, 5]:
            return "Autumn"
        elif month in [6, 7, 8]:
            return "Winter"
        else:
            return "Spring"


def parse_raw_to_df(city: str, payload: Dict) -> pd.DataFrame:
    """Converts a single city's raw API response into a DataFrame."""
    lat = float(payload.get("latitude", 0.0))
    lon = float(payload.get("longitude", 0.0))
    elevation = float(payload.get("elevation", 0.0))
    daily = payload.get("daily", {})

    if not daily or "time" not in daily:
        return pd.DataFrame()

    return pd.DataFrame({
        "city": city,
        "date": daily.get("time", []),
        "latitude": lat,
        "longitude": lon,
        "elevation": elevation,
        "temperature_max": daily.get("temperature_2m_max", []),
        "temperature_min": daily.get("temperature_2m_min", []),
        "precipitation": daily.get("precipitation_sum", []),
        "wind_speed_max": daily.get("wind_speed_10m_max", []),
    })


def transform(raw_data: Dict[str, Dict]) -> pd.DataFrame:
    """
    Full transformation pipeline:
    1. Parse all cities into one DataFrame
    2. Clean nulls and duplicates
    3. Engineer all analytics features
    """
    # 1. Parse and combine
    dfs = []
    for city, payload in raw_data.items():
        df = parse_raw_to_df(city, payload)
        if not df.empty:
            dfs.append(df)
            logger.info(f"  Parsed {city}: {len(df)} rows")

    if not dfs:
        raise ValueError("No data could be parsed from API responses.")

    combined = pd.concat(dfs, ignore_index=True)

    # 2. Clean
    combined["date"] = pd.to_datetime(combined["date"])
    numeric_cols = ["temperature_max", "temperature_min", "precipitation", "wind_speed_max"]
    for col in numeric_cols:
        combined[col] = combined.groupby("city")[col].transform(lambda s: s.ffill().bfill())
        combined[col] = combined[col].fillna(0.0)
    combined = combined.drop_duplicates(subset=["city", "date"]).reset_index(drop=True)

    # 3. Feature engineering
    combined["year"] = combined["date"].dt.year
    combined["month"] = combined["date"].dt.month
    combined["day"] = combined["date"].dt.day
    combined["day_name"] = combined["date"].dt.day_name()
    combined["temp_range"] = (combined["temperature_max"] - combined["temperature_min"]).round(2)
    combined["temperature_mean"] = (
        (combined["temperature_max"] + combined["temperature_min"]) / 2.0
    ).round(2)

    conditions = [
        combined["temperature_max"] >= 32.0,
        (combined["temperature_max"] >= 18.0) & (combined["temperature_max"] < 32.0),
        combined["temperature_max"] < 18.0,
    ]
    combined["feels_like_category"] = np.select(conditions, ["Hot", "Mild", "Cold"], default="Mild")
    combined["is_rainy_day"] = combined["precipitation"] > 1.0
    combined = combined.sort_values(by=["city", "date"]).reset_index(drop=True)
    combined["rolling_7d_avg_temp"] = (
        combined.groupby("city")["temperature_max"]
        .transform(lambda s: s.rolling(window=7, min_periods=1).mean())
        .round(2)
    )
    combined["season"] = [
        determine_season(m, lat)
        for m, lat in zip(combined["month"], combined["latitude"])
    ]

    def calc_heatwave(series):
        threshold = np.percentile(series.dropna(), 95)
        return series > threshold

    combined["heatwave_flag"] = (
        combined.groupby("city")["temperature_max"].transform(calc_heatwave)
    )

    # Format date back to string for CSV/DB compatibility
    combined["date"] = combined["date"].dt.strftime("%Y-%m-%d")

    logger.info(f"Transformation complete: {combined.shape[0]} rows, {combined.shape[1]} columns")
    return combined


# ---------------------------------------------------------------------------
# LOAD: Save results to S3 (CSV + SQLite + raw JSON)
# ---------------------------------------------------------------------------

def upload_to_s3(body: bytes, s3_key: str, content_type: str = "application/octet-stream"):
    """Uploads bytes to S3."""
    s3 = boto3.client("s3", region_name=S3_REGION)
    s3.put_object(
        Bucket=S3_BUCKET,
        Key=s3_key,
        Body=body,
        ContentType=content_type,
    )
    logger.info(f"  ↑ Uploaded s3://{S3_BUCKET}/{s3_key} ({len(body)} bytes)")


def load_to_s3(df: pd.DataFrame, raw_data: Dict[str, Dict]) -> Dict[str, str]:
    """
    Saves all outputs to S3:
    1. Raw JSON files      → s3://bucket/raw/<city>_raw.json
    2. Cleaned CSV         → s3://bucket/cleaned/weather_clean.csv
    3. SQLite database     → s3://bucket/db/weather.db
    """
    results = {}

    # 1. Upload raw JSON for each city
    for city, payload in raw_data.items():
        key = f"raw/{city.lower()}_raw.json"
        body = json.dumps(payload, indent=2).encode("utf-8")
        upload_to_s3(body, key, "application/json")
        results[f"raw_{city}"] = key

    # 2. Upload cleaned CSV
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    csv_key = "cleaned/weather_clean.csv"
    upload_to_s3(csv_buffer.getvalue().encode("utf-8"), csv_key, "text/csv")
    results["cleaned_csv"] = csv_key

    # 3. Create and upload SQLite database
    # Lambda has a writable /tmp directory (up to 512 MB)
    tmp_db_path = os.path.join(tempfile.gettempdir(), "weather.db")
    conn = sqlite3.connect(tmp_db_path)
    df.to_sql("weather", conn, if_exists="replace", index=False)
    conn.close()

    with open(tmp_db_path, "rb") as f:
        db_bytes = f.read()
    upload_to_s3(db_bytes, "db/weather.db", "application/x-sqlite3")
    results["sqlite_db"] = "db/weather.db"

    # Clean up temp file
    os.remove(tmp_db_path)

    return results


# ---------------------------------------------------------------------------
# LAMBDA HANDLER (Entry Point)
# ---------------------------------------------------------------------------

def lambda_handler(event, context):
    """
    AWS Lambda entry point.

    🧠 What are event and context?
    - event: The input data that triggered this function (e.g., from EventBridge,
             API Gateway, or manual invocation). We don't use it here — we always
             run the full ETL.
    - context: AWS metadata (function name, memory limit, time remaining, etc.).
               Useful for logging but we don't need it for the ETL logic.

    Returns:
        dict: Summary of the ETL run with statusCode for API Gateway compatibility.
    """
    start_time = datetime.utcnow()
    logger.info("=" * 60)
    logger.info("🚀 WeatherPulse Lambda ETL — Starting")
    logger.info(f"S3 Bucket: {S3_BUCKET} | Region: {S3_REGION}")
    logger.info(f"Cities: {list(CITIES.keys())}")
    logger.info("=" * 60)

    try:
        # Step 1: Extract
        logger.info("\n>>> [1/3] EXTRACTION PHASE <<<")
        raw_data = extract_all_cities()
        logger.info(f"Extracted data for {len(raw_data)} cities")

        # Step 2: Transform
        logger.info("\n>>> [2/3] TRANSFORMATION PHASE <<<")
        df = transform(raw_data)

        # Step 3: Load to S3
        logger.info("\n>>> [3/3] LOADING TO S3 PHASE <<<")
        s3_results = load_to_s3(df, raw_data)

        duration = (datetime.utcnow() - start_time).total_seconds()
        summary = {
            "status": "success",
            "cities_processed": len(raw_data),
            "total_records": len(df),
            "s3_bucket": S3_BUCKET,
            "files_uploaded": s3_results,
            "duration_seconds": round(duration, 2),
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        logger.info("\n" + "=" * 60)
        logger.info(f"🎉 Lambda ETL completed in {duration:.2f}s")
        logger.info(f"Records processed: {len(df)}")
        logger.info(f"Files uploaded: {len(s3_results)}")
        logger.info("=" * 60)

        return {
            "statusCode": 200,
            "body": json.dumps(summary, indent=2),
        }

    except Exception as e:
        logger.error(f"❌ Lambda ETL failed: {str(e)}", exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({
                "status": "error",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }),
        }


# ---------------------------------------------------------------------------
# Local testing: Run this file directly to test the Lambda logic locally
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Simulate a Lambda invocation locally
    result = lambda_handler({}, None)
    print("\n--- Lambda Response ---")
    print(json.dumps(json.loads(result["body"]), indent=2))
