"""
WeatherPulse - Data Extraction Module (E in ETL)
Fetches historical daily weather data from the Open-Meteo Archive API
for the selected top 5 cities and saves the raw JSON payloads into data/raw/.
"""

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict
import requests

# Set up logging for clean terminal feedback
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

# Project paths (resolved relative to this file's location)
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = BASE_DIR / "data" / "raw"

# Open-Meteo API configuration
ARCHIVE_API_URL = "https://archive-api.open-meteo.com/v1/archive"
START_DATE = "2024-01-01"
END_DATE = "2024-12-31"

DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "wind_speed_10m_max",
]

# Top 5 target cities with geographical coordinates
CITIES: Dict[str, Dict[str, float]] = {
    "Bangalore": {"lat": 12.9716, "lon": 77.5946},
    "Chennai":   {"lat": 13.0827, "lon": 80.2707},
    "Mumbai":    {"lat": 19.0760, "lon": 72.8777},
    "Delhi":     {"lat": 28.6139, "lon": 77.2090},
    "Hyderabad": {"lat": 17.3850, "lon": 78.4867},
}


def fetch_city_weather(city: str, lat: float, lon: float) -> Dict[str, Any]:
    """
    Sends an HTTP GET request to Open-Meteo Archive API for a single city.
    
    Args:
        city: City name string
        lat: Latitude coordinate
        lon: Longitude coordinate
        
    Returns:
        dict: Parsed JSON response from Open-Meteo
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": DAILY_VARIABLES,
        "timezone": "auto",
    }

    logging.info(f"Extracting {city} (lat: {lat}, lon: {lon}) for {START_DATE} to {END_DATE}...")
    response = requests.get(ARCHIVE_API_URL, params=params, timeout=20)
    response.raise_for_status()  # Raises HTTPError if status code is not 200 OK
    return response.json()


def save_raw_json(city: str, data: Dict[str, Any]) -> Path:
    """
    Saves the extracted JSON dictionary into data/raw/<city_name>_raw.json.
    
    Args:
        city: City name
        data: JSON response payload
        
    Returns:
        Path: Path to saved file
    """
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    file_path = RAW_DATA_DIR / f"{city.lower()}_raw.json"
    
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        
    logging.info(f"Saved raw data for {city} -> {file_path.name}")
    return file_path


def run_extraction() -> Dict[str, Path]:
    """
    Runs the extraction process for all 5 target cities.
    Can be imported by etl/pipeline.py or run standalone.
    
    Returns:
        dict: Mapping of city name to saved file path
    """
    logging.info("=" * 60)
    logging.info("Starting WeatherPulse Extraction Phase (Open-Meteo)")
    logging.info(f"Target Cities: {list(CITIES.keys())}")
    logging.info("=" * 60)

    saved_files: Dict[str, Path] = {}

    for city, coords in CITIES.items():
        try:
            data = fetch_city_weather(city, coords["lat"], coords["lon"])
            saved_path = save_raw_json(city, data)
            saved_files[city] = saved_path
        except requests.exceptions.RequestException as e:
            logging.error(f"Failed to fetch data for {city}: {e}")
            raise

    logging.info("=" * 60)
    logging.info(f"Extraction completed successfully! {len(saved_files)} files saved to {RAW_DATA_DIR}")
    logging.info("=" * 60)
    return saved_files


if __name__ == "__main__":
    run_extraction()
