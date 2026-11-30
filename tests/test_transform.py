"""
Unit tests for etl/transform.py
Tests parsing, cleaning (nulls, duplicates), and feature engineering (volatility, categories, rolling averages, anomalies).
"""

from pathlib import Path
import sys
import unittest
import numpy as np
import pandas as pd

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from etl import transform


class TestTransformModule(unittest.TestCase):
    """Test suite for data transformation functions."""

    def setUp(self):
        # Create a small, realistic mock DataFrame for testing
        dates = pd.date_range("2024-01-01", periods=10, freq="D")
        self.sample_df = pd.DataFrame({
            "city": ["Mumbai"] * 10,
            "date": dates,
            "latitude": [19.0760] * 10,
            "longitude": [72.8777] * 10,
            "elevation": [14.0] * 10,
            "temperature_max": [30.0, 31.0, 33.0, 35.0, 15.0, 20.0, 25.0, 28.0, 36.0, 38.0],
            "temperature_min": [20.0, 21.0, 22.0, 24.0, 10.0, 12.0, 15.0, 18.0, 25.0, 26.0],
            "precipitation": [0.0, 0.5, 2.0, 15.0, 0.0, 0.0, 1.2, 0.0, 0.0, 0.0],
            "wind_speed_max": [10.0, 12.0, 15.0, 20.0, 8.0, 9.0, 11.0, 14.0, 10.0, 12.0],
        })

    def test_determine_season_northern_hemisphere(self):
        """Test season mapping for Northern Hemisphere (lat >= 0)."""
        self.assertEqual(transform.determine_season(1, 19.0), "Winter")    # January
        self.assertEqual(transform.determine_season(4, 19.0), "Spring")    # April
        self.assertEqual(transform.determine_season(7, 19.0), "Summer")    # July
        self.assertEqual(transform.determine_season(10, 19.0), "Autumn")   # October

    def test_determine_season_southern_hemisphere(self):
        """Test inverted season mapping for Southern Hemisphere (lat < 0)."""
        self.assertEqual(transform.determine_season(1, -33.8), "Summer")   # January in Sydney is Summer
        self.assertEqual(transform.determine_season(7, -33.8), "Winter")   # July in Sydney is Winter

    def test_clean_dataframe_removes_duplicates(self):
        """Verify that duplicate (city, date) rows are identified and eliminated."""
        df_with_dupes = pd.concat([self.sample_df, self.sample_df.iloc[[0]]], ignore_index=True)
        self.assertEqual(len(df_with_dupes), 11)

        cleaned = transform.clean_dataframe(df_with_dupes)
        self.assertEqual(len(cleaned), 10)

    def test_clean_dataframe_imputes_nulls(self):
        """Verify missing values are handled via forward/backward fill per city without residual nulls."""
        df_with_nulls = self.sample_df.copy()
        df_with_nulls.loc[2, "temperature_max"] = np.nan
        df_with_nulls.loc[5, "precipitation"] = np.nan

        cleaned = transform.clean_dataframe(df_with_nulls)
        self.assertEqual(cleaned["temperature_max"].isnull().sum(), 0)
        self.assertEqual(cleaned["precipitation"].isnull().sum(), 0)

    def test_engineer_features_calculations(self):
        """Verify engineered features: temp_range, mean, categories, flags, rolling avg."""
        df_cleaned = transform.clean_dataframe(self.sample_df)
        df_enriched = transform.engineer_features(df_cleaned)

        # 1. temp_range = max - min
        expected_range = (df_enriched["temperature_max"] - df_enriched["temperature_min"]).round(2)
        pd.testing.assert_series_equal(df_enriched["temp_range"], expected_range, check_names=False)

        # 2. feels_like_category
        # Temp 35.0 -> Hot, Temp 20.0 -> Mild, Temp 15.0 -> Cold
        self.assertEqual(df_enriched.loc[df_enriched["temperature_max"] == 35.0, "feels_like_category"].iloc[0], "Hot")
        self.assertEqual(df_enriched.loc[df_enriched["temperature_max"] == 20.0, "feels_like_category"].iloc[0], "Mild")
        self.assertEqual(df_enriched.loc[df_enriched["temperature_max"] == 15.0, "feels_like_category"].iloc[0], "Cold")

        # 3. is_rainy_day
        # Precipitation 15.0 -> True, 0.5 -> False
        self.assertTrue(df_enriched.loc[df_enriched["precipitation"] == 15.0, "is_rainy_day"].iloc[0])
        self.assertFalse(df_enriched.loc[df_enriched["precipitation"] == 0.5, "is_rainy_day"].iloc[0])

        # 4. rolling_7d_avg_temp
        self.assertIn("rolling_7d_avg_temp", df_enriched.columns)
        self.assertEqual(df_enriched["rolling_7d_avg_temp"].isnull().sum(), 0)

        # 5. heatwave_flag (boolean)
        self.assertIn("heatwave_flag", df_enriched.columns)
        self.assertEqual(df_enriched["heatwave_flag"].dtype, bool)


if __name__ == "__main__":
    unittest.main()
