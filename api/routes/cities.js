/**
 * WeatherPulse - Cities API Route
 * 
 * Endpoints:
 * - GET /api/cities        -> List all tracked cities with coordinates, elevation, date coverage, and record counts.
 * - GET /api/cities/:city  -> Fetch detailed metadata for a single specific city.
 */

const express = require('express');
const router = express.Router();
const db = require('../db');

// GET /api/cities - List all cities with geographical and coverage metadata
router.get('/', async (req, res, next) => {
  try {
    const sql = `
      SELECT 
        city,
        latitude,
        longitude,
        elevation,
        MIN(date) AS start_date,
        MAX(date) AS end_date,
        COUNT(*) AS total_records,
        ROUND(AVG(temperature_mean), 2) AS annual_avg_temp,
        ROUND(SUM(precipitation), 2) AS annual_precipitation
      FROM weather_daily
      GROUP BY city, latitude, longitude, elevation
      ORDER BY city ASC;
    `;

    const result = await db.query(sql);

    res.json({
      success: true,
      count: result.rows.length,
      cities: result.rows.map(row => ({
        city: row.city,
        coordinates: {
          latitude: parseFloat(row.latitude),
          longitude: parseFloat(row.longitude)
        },
        elevation_meters: parseFloat(row.elevation),
        coverage: {
          start_date: row.start_date,
          end_date: row.end_date,
          total_days: parseInt(row.total_records, 10)
        },
        annual_stats: {
          avg_temperature_celsius: parseFloat(row.annual_avg_temp),
          total_precipitation_mm: parseFloat(row.annual_precipitation)
        }
      }))
    });
  } catch (err) {
    next(err);
  }
});

// GET /api/cities/:city - Get single city metadata
router.get('/:city', async (req, res, next) => {
  try {
    const cityName = req.params.city.trim();
    const sql = `
      SELECT 
        city,
        latitude,
        longitude,
        elevation,
        MIN(date) AS start_date,
        MAX(date) AS end_date,
        COUNT(*) AS total_records,
        ROUND(AVG(temperature_mean), 2) AS annual_avg_temp,
        ROUND(MIN(temperature_min), 2) AS min_recorded_temp,
        ROUND(MAX(temperature_max), 2) AS max_recorded_temp,
        ROUND(SUM(precipitation), 2) AS annual_precipitation,
        SUM(CASE WHEN heatwave_flag = 1 OR heatwave_flag = true THEN 1 ELSE 0 END) AS heatwave_days,
        SUM(CASE WHEN is_rainy_day = 1 OR is_rainy_day = true THEN 1 ELSE 0 END) AS rainy_days
      FROM weather_daily
      WHERE LOWER(city) = LOWER($1)
      GROUP BY city, latitude, longitude, elevation;
    `;

    const result = await db.query(sql, [cityName]);

    if (result.rows.length === 0) {
      return res.status(404).json({
        success: false,
        error: 'City Not Found',
        message: `No weather data available for city: '${cityName}'`
      });
    }

    const row = result.rows[0];
    res.json({
      success: true,
      city: row.city,
      coordinates: {
        latitude: parseFloat(row.latitude),
        longitude: parseFloat(row.longitude)
      },
      elevation_meters: parseFloat(row.elevation),
      coverage: {
        start_date: row.start_date,
        end_date: row.end_date,
        total_days: parseInt(row.total_records, 10)
      },
      climate_profile: {
        avg_temp: parseFloat(row.annual_avg_temp),
        min_temp: parseFloat(row.min_recorded_temp),
        max_temp: parseFloat(row.max_recorded_temp),
        total_precipitation_mm: parseFloat(row.annual_precipitation),
        heatwave_days: parseInt(row.heatwave_days || 0, 10),
        rainy_days: parseInt(row.rainy_days || 0, 10)
      }
    });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
