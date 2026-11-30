"""
Unit tests for etl/extract.py
Tests API querying, parameter formatting, error handling, and JSON persistence.
"""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from etl import extract


class TestExtractModule(unittest.TestCase):
    """Test suite for data extraction functions."""

    def setUp(self):
        self.sample_city = "Bangalore"
        self.sample_coords = {"lat": 12.9716, "lon": 77.5946}
        self.mock_api_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "elevation": 910.0,
            "daily": {
                "time": ["2024-01-01", "2024-01-02"],
                "temperature_2m_max": [28.5, 29.0],
                "temperature_2m_min": [16.0, 16.5],
                "precipitation_sum": [0.0, 2.5],
                "wind_speed_10m_max": [12.0, 14.0],
            },
        }

    def test_cities_dictionary_not_empty(self):
        """Ensure target cities dict is configured with latitude and longitude."""
        self.assertGreater(len(extract.CITIES), 0)
        for city, coords in extract.CITIES.items():
            self.assertIn("lat", coords)
            self.assertIn("lon", coords)
            self.assertIsInstance(coords["lat"], (int, float))
            self.assertIsInstance(coords["lon"], (int, float))

    @patch("etl.extract.requests.get")
    def test_fetch_city_weather_success(self, mock_get):
        """Test successful HTTP GET call and payload retrieval."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = self.mock_api_payload
        mock_get.return_value = mock_response

        data = extract.fetch_city_weather(self.sample_city, self.sample_coords["lat"], self.sample_coords["lon"])

        self.assertEqual(data["latitude"], 12.97)
        self.assertIn("daily", data)
        self.assertEqual(len(data["daily"]["time"]), 2)
        mock_get.assert_called_once()

    @patch("etl.extract.requests.get")
    def test_fetch_city_weather_http_error(self, mock_get):
        """Test that HTTP errors raise an exception."""
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = extract.requests.exceptions.HTTPError("404 Client Error")
        mock_get.return_value = mock_response

        with self.assertRaises(extract.requests.exceptions.HTTPError):
            extract.fetch_city_weather("UnknownCity", 0.0, 0.0)

    def test_save_raw_json(self):
        """Test saving payload to a JSON file."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_path = Path(tmp_dir)
            with patch("etl.extract.RAW_DATA_DIR", temp_path):
                saved_file = extract.save_raw_json("Bangalore", self.mock_api_payload)

                self.assertTrue(saved_file.exists())
                self.assertEqual(saved_file.name, "bangalore_raw.json")

                with open(saved_file, "r", encoding="utf-8") as f:
                    content = json.load(f)
                self.assertEqual(content["latitude"], 12.97)


if __name__ == "__main__":
    unittest.main()
