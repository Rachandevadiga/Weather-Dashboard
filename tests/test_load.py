"""
Unit tests for etl/load.py
Tests SQLite database export, CSV export, and PostgreSQL resilience.
"""

from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import pandas as pd

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from etl import load


class TestLoadModule(unittest.TestCase):
    """Test suite for data loading and exporting functions."""

    def setUp(self):
        self.sample_df = pd.DataFrame({
            "city": ["Mumbai", "Delhi"],
            "date": ["2024-01-01", "2024-01-01"],
            "latitude": [19.0760, 28.6139],
            "longitude": [72.8777, 77.2090],
            "elevation": [14.0, 216.0],
            "temperature_max": [30.0, 20.0],
            "temperature_min": [20.0, 8.0],
            "precipitation": [0.0, 0.0],
            "wind_speed_max": [10.0, 15.0],
            "year": [2024, 2024],
            "month": [1, 1],
            "day": [1, 1],
            "day_name": ["Monday", "Monday"],
            "temp_range": [10.0, 12.0],
            "temperature_mean": [25.0, 14.0],
            "feels_like_category": ["Mild", "Mild"],
            "is_rainy_day": [False, False],
            "rolling_7d_avg_temp": [30.0, 20.0],
            "season": ["Winter", "Winter"],
            "heatwave_flag": [False, False],
        })

    def test_load_to_sqlite(self):
        """Test writing DataFrame into SQLite database file."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_db = Path(tmp_dir) / "test_weather.db"
            count = load.load_to_sqlite(self.sample_df, db_path=temp_db, table_name="test_weather")

            self.assertEqual(count, 2)
            self.assertTrue(temp_db.exists())

            # Verify by querying the sqlite file directly
            conn = sqlite3.connect(temp_db)
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM test_weather")
                self.assertEqual(cursor.fetchone()[0], 2)
            finally:
                conn.close()

    def test_export_to_csv(self):
        """Test exporting clean DataFrame to CSV format."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_csv = Path(tmp_dir) / "test_clean.csv"
            saved_path = load.export_to_csv(self.sample_df, csv_path=temp_csv)

            self.assertTrue(saved_path.exists())
            df_read = pd.read_csv(saved_path)
            self.assertEqual(len(df_read), 2)
            self.assertListEqual(list(df_read.columns), list(self.sample_df.columns))

    def test_load_to_postgres_handles_connection_failure(self):
        """Verify PostgreSQL loader fails gracefully without crashing when server is unreachable."""
        # Port 59999 is intentionally invalid
        result = load.load_to_postgres(self.sample_df, port=59999)
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
