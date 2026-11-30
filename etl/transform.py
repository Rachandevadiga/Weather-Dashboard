"""
WeatherPulse - Data Transformation Module (T in ETL)
Cleans raw JSON weather payloads from data/raw/, enriches them with
feature-engineered metrics using Pandas & NumPy, and returns a consolidated DataFrame.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = BASE_DIR / "data" / "raw"
CLEANED_DATA_DIR = BASE_DIR / "data" / "cleaned"


def determine_season(month: int, latitude: float) -> str:
    """
    Determines season based on the calendar month and hemisphere (latitude).

    Northern Hemisphere (lat >= 0):
      - Winter: Dec, Jan, Feb
      - Spring: Mar, Apr, May
      - Summer: Jun, Jul, Aug
      - Autumn: Sep, Oct, Nov

    Southern Hemisphere (lat < 0, e.g. Sydney):
      - Inverted seasons by 6 months.
    """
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


def parse_raw_json_to_df(json_path: Path) -> pd.DataFrame:
    """
    Reads a single raw city JSON file and converts the 'daily' object into a Pandas DataFrame.
    Injects top-level metadata (city, latitude, longitude, elevation).
    """
    with open(json_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    # Derive city name from filename (e.g. 'mumbai_raw.json' -> 'Mumbai')
    city_name = json_path.stem.replace("_raw", "").capitalize()

    # Extract metadata
    lat = float(payload.get("latitude", 0.0))
    lon = float(payload.get("longitude", 0.0))
    elevation = float(payload.get("elevation", 0.0))

    daily_data = payload.get("daily", {})
    if not daily_data or "time" not in daily_data:
        logging.warning(f"No daily data found in {json_path.name}")
        return pd.DataFrame()

    df = pd.DataFrame({
        "city": city_name,
        "date": daily_data.get("time", []),
        "latitude": lat,
        "longitude": lon,
        "elevation": elevation,
        "temperature_max": daily_data.get("temperature_2m_max", []),
        "temperature_min": daily_data.get("temperature_2m_min", []),
        "precipitation": daily_data.get("precipitation_sum", []),
        "wind_speed_max": daily_data.get("wind_speed_10m_max", []),
    })

    return df


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Performs data cleaning:
    1. Converts date string to pandas datetime
    2. Checks and logs missing/null values
    3. Imputes missing numeric values using forward-fill / backward-fill per city
    4. Removes duplicate records if any exist
    """
    initial_len = len(df)

    # 1. Date conversion
    df["date"] = pd.to_datetime(df["date"])

    # 2. Check nulls
    null_counts = df.isnull().sum()
    total_nulls = null_counts.sum()
    if total_nulls > 0:
        logging.warning(f"Found {total_nulls} null values before cleaning:\n{null_counts[null_counts > 0]}")

    # 3. Impute missing values numeric columns per city group
    numeric_cols = ["temperature_max", "temperature_min", "precipitation", "wind_speed_max"]
    for col in numeric_cols:
        # Group by city and fill missing values with forward then backward fill
        df[col] = df.groupby("city")[col].transform(lambda s: s.ffill().bfill())
        # If still null (e.g. all empty), fill with 0
        df[col] = df[col].fillna(0.0)

    # 4. Remove duplicate entries based on city and date
    df = df.drop_duplicates(subset=["city", "date"]).reset_index(drop=True)
    if len(df) < initial_len:
        logging.info(f"Removed {initial_len - len(df)} duplicate records.")

    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Enriches dataset with statistical, temporal, and meteorological features:
    - Calendar dimensions: year, month, day, day_name
    - temp_range: temperature_max - temperature_min (daily volatility)
    - temperature_mean: average of max and min
    - feels_like_category: NumPy vectorized conditional (Hot / Mild / Cold)
    - is_rainy_day: Boolean flag if precipitation > 1.0 mm
    - rolling_7d_avg_temp: 7-day rolling mean of max temperature per city
    - season: calendar + hemisphere based categorization
    - heatwave_flag: NumPy percentile threshold (temp_max > 95th percentile per city)
    """
    # 1. Date parts
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["day"] = df["date"].dt.day
    df["day_name"] = df["date"].dt.day_name()

    # 2. Temperature calculations
    df["temp_range"] = (df["temperature_max"] - df["temperature_min"]).round(2)
    df["temperature_mean"] = ((df["temperature_max"] + df["temperature_min"]) / 2.0).round(2)

    # 3. Feels like category using NumPy conditional logic (np.select)
    # Hot: >= 32°C, Mild: 18°C to <32°C, Cold: < 18°C
    conditions = [
        df["temperature_max"] >= 32.0,
        (df["temperature_max"] >= 18.0) & (df["temperature_max"] < 32.0),
        df["temperature_max"] < 18.0,
    ]
    choices = ["Hot", "Mild", "Cold"]
    df["feels_like_category"] = np.select(conditions, choices, default="Mild")

    # 4. Rainy day indicator (> 1.0mm is standard meteorological rainy day)
    df["is_rainy_day"] = df["precipitation"] > 1.0

    # Sort chronologically before rolling calculations
    df = df.sort_values(by=["city", "date"]).reset_index(drop=True)

    # 5. 7-Day rolling average temperature (calculated per city)
    # min_periods=1 ensures initial days get a smoothed average without NaN
    df["rolling_7d_avg_temp"] = (
        df.groupby("city")["temperature_max"]
        .transform(lambda s: s.rolling(window=7, min_periods=1).mean())
        .round(2)
    )

    # 6. Season classification based on month and latitude
    df["season"] = [
        determine_season(month, lat)
        for month, lat in zip(df["month"], df["latitude"])
    ]

    # 7. Heatwave detection using NumPy 95th percentile per city
    # In meteorology, an extreme heat day is specific to local climatic thresholds.
    def calculate_heatwave_flag(series: pd.Series) -> pd.Series:
        threshold = np.percentile(series.dropna(), 95)
        return series > threshold

    df["heatwave_flag"] = (
        df.groupby("city")["temperature_max"]
        .transform(calculate_heatwave_flag)
    )

    # Format date back to clean ISO 'YYYY-MM-DD' string for database / CSV compatibility
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")

    return df


def run_transformation(raw_dir: Optional[Path] = None) -> pd.DataFrame:
    """
    Main transformation entry point:
    1. Loads all raw JSON files from data/raw/
    2. Cleans records
    3. Engineers analytics features
    4. Prints summary diagnostics and returns consolidated DataFrame
    """
    input_dir = raw_dir or RAW_DATA_DIR
    json_files = list(input_dir.glob("*_raw.json"))

    if not json_files:
        raise FileNotFoundError(f"No *_raw.json files found in {input_dir}. Run etl/extract.py first!")

    logging.info("=" * 60)
    logging.info(f"Starting WeatherPulse Transformation Phase (Pandas & NumPy)")
    logging.info(f"Found {len(json_files)} raw files to transform in {input_dir.name}")
    logging.info("=" * 60)

    # Parse and concatenate all cities
    city_dfs: List[pd.DataFrame] = []
    for f in sorted(json_files):
        df_city = parse_raw_json_to_df(f)
        if not df_city.empty:
            logging.info(f"Loaded {f.name}: {len(df_city)} rows")
            city_dfs.append(df_city)

    if not city_dfs:
        raise ValueError("No valid city data could be parsed from raw JSON files.")

    combined_df = pd.concat(city_dfs, ignore_index=True)
    logging.info(f"Combined total records: {len(combined_df)} rows")

    # Clean
    cleaned_df = clean_dataframe(combined_df)

    # Feature Engineer
    enriched_df = engineer_features(cleaned_df)

    logging.info("=" * 60)
    logging.info("Transformation completed successfully!")
    logging.info(f"Final DataFrame shape: {enriched_df.shape} (rows, columns)")
    logging.info(f"Columns: {list(enriched_df.columns)}")
    logging.info(f"Cities included: {enriched_df['city'].unique().tolist()}")
    logging.info(f"Null count across all columns: {enriched_df.isnull().sum().sum()}")
    logging.info("=" * 60)

    return enriched_df


if __name__ == "__main__":
    df_transformed = run_transformation()
    print("\n--- SAMPLE TRANSFORMED DATA (Top 5 rows) ---")
    print(df_transformed.head())

    print("\n--- SUMMARY STATS BY CITY ---")
    city_summary = df_transformed.groupby("city").agg(
        avg_temp=("temperature_mean", "mean"),
        max_temp=("temperature_max", "max"),
        total_rain=("precipitation", "sum"),
        rainy_days=("is_rainy_day", "sum"),
        heatwave_days=("heatwave_flag", "sum"),
    ).round(2)
    print(city_summary)
