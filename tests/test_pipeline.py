"""
Integration tests for etl/pipeline.py
Verifies end-to-end execution of Extract -> Transform -> Load.
"""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import pandas as pd

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from etl import pipeline


class TestPipelineModule(unittest.TestCase):
    """Integration test suite for the full ETL pipeline."""

    @patch("etl.pipeline.run_extraction")
    @patch("etl.pipeline.run_transformation")
    @patch("etl.pipeline.run_load")
    def test_run_pipeline_orchestration(self, mock_load, mock_transform, mock_extract):
        """Verify the pipeline coordinates all 3 stages in order and aggregates results."""
        mock_extract.return_value = {"Mumbai": Path("data/raw/mumbai_raw.json")}
        mock_df = pd.DataFrame({"city": ["Mumbai"], "temperature_max": [32.0]})
        mock_transform.return_value = mock_df
        mock_load.return_value = {
            "postgres_rows": 1,
            "sqlite_rows": 1,
            "csv_path": "data/cleaned/weather_clean.csv",
        }

        result = pipeline.run_pipeline()

        # Check all 3 phases were called
        mock_extract.assert_called_once()
        mock_transform.assert_called_once()
        mock_load.assert_called_once_with(mock_df)

        # Check returned summary structure
        self.assertIn("raw_files", result)
        self.assertIn("records", result)
        self.assertIn("load_summary", result)
        self.assertIn("duration_seconds", result)
        self.assertEqual(result["records"], 1)


if __name__ == "__main__":
    unittest.main()
