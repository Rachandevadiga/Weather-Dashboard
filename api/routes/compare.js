/**
 * WeatherPulse - Compare API Route
 * 
 * Endpoints:
 * - GET /api/compare?cities=Mumbai,Delhi,Bangalore
 *   Query Parameters:
 *   - cities (required): Comma-separated list of at least 2 cities to compare.
 */

const express = require('express');
const router = express.Router();
const db = require('../db');

router.get('/', async (req, res, next) => {
  try {
    const rawCities = req.query.cities;

    if (!rawCities) {
      return res.status(400).json({
        success: false,
        error: 'Missing Required Parameter',
        message: "The query parameter 'cities' is required with at least 2 cities. Example: /api/compare?cities=Mumbai,Delhi"
      });
    }

    // Parse and deduplicate cities list
    const cityList = Array.isArray(rawCities)
      ? rawCities.map(c => c.trim()).filter(Boolean)
      : rawCities.split(',').map(c => c.trim()).filter(Boolean);

    if (cityList.length < 2) {
      return res.status(400).json({
        success: false,
        error: 'Insufficient Cities',
        message: `Comparison requires at least 2 cities. You provided ${cityList.length}. Example: /api/compare?cities=Mumbai,Delhi`
      });
    }

    // Build parameterized query for the list of cities
    const placeholders = cityList.map((_, i) => `$${i + 1}`).join(', ');
    const lowerCityParams = cityList.map(c => c.toLowerCase());

    const summarySql = `
      SELECT 
        city,
        latitude,
        longitude,
        elevation,
        COUNT(*) AS total_days,
        ROUND(AVG(temperature_mean), 2) AS avg_temperature,
        ROUND(MIN(temperature_min), 2) AS min_temperature,
        ROUND(MAX(temperature_max), 2) AS max_temperature,
        ROUND(MAX(temperature_max) - MIN(temperature_min), 2) AS overall_temp_swing,
        ROUND(AVG(temp_range), 2) AS avg_daily_diurnal_range,
        ROUND(SUM(precipitation), 2) AS total_precipitation,
        ROUND(AVG(wind_speed_max), 2) AS avg_wind_speed,
        SUM(CASE WHEN is_rainy_day = 1 OR is_rainy_day = true THEN 1 ELSE 0 END) AS rainy_days,
        SUM(CASE WHEN heatwave_flag = 1 OR heatwave_flag = true THEN 1 ELSE 0 END) AS heatwave_days
      FROM weather_daily
      WHERE LOWER(city) IN (${placeholders})
      GROUP BY city, latitude, longitude, elevation
      ORDER BY avg_temperature DESC;
    `;

    const summaryRes = await db.query(summarySql, lowerCityParams);

    if (summaryRes.rows.length === 0) {
      return res.status(404).json({
        success: false,
        error: 'Cities Not Found',
        message: `None of the requested cities (${cityList.join(', ')}) were found in the database.`
      });
    }

    // Check if any requested city was missing
    const foundCityNames = summaryRes.rows.map(r => r.city.toLowerCase());
    const missingCities = cityList.filter(c => !foundCityNames.includes(c.toLowerCase()));

    // Monthly breakdown for comparative charts
    const monthlySql = `
      SELECT 
        city,
        month,
        ROUND(AVG(temperature_mean), 2) AS avg_temp,
        ROUND(SUM(precipitation), 2) AS total_precipitation
      FROM weather_daily
      WHERE LOWER(city) IN (${placeholders})
      GROUP BY city, month
      ORDER BY month ASC, city ASC;
    `;

    const monthlyRes = await db.query(monthlySql, lowerCityParams);

    // Group monthly data by month
    const monthlyComparison = {};
    for (let m = 1; m <= 12; m++) {
      monthlyComparison[m] = {};
    }
    monthlyRes.rows.forEach(row => {
      const m = parseInt(row.month, 10);
      if (monthlyComparison[m]) {
        monthlyComparison[m][row.city] = {
          avg_temp_celsius: parseFloat(row.avg_temp),
          precipitation_mm: parseFloat(row.total_precipitation)
        };
      }
    });

    // Determine rankings
    const rows = summaryRes.rows;
    const hottest = [...rows].sort((a, b) => parseFloat(b.avg_temperature) - parseFloat(a.avg_temperature))[0];
    const coldest = [...rows].sort((a, b) => parseFloat(a.avg_temperature) - parseFloat(b.avg_temperature))[0];
    const rainiest = [...rows].sort((a, b) => parseFloat(b.total_precipitation) - parseFloat(a.total_precipitation))[0];
    const mostHeatwaves = [...rows].sort((a, b) => parseInt(b.heatwave_days || 0, 10) - parseInt(a.heatwave_days || 0, 10))[0];

    res.json({
      success: true,
      cities_compared: rows.map(r => r.city),
      missing_cities: missingCities.length > 0 ? missingCities : undefined,
      highlights: {
        hottest_city: { city: hottest.city, avg_temp: parseFloat(hottest.avg_temperature) },
        coldest_city: { city: coldest.city, avg_temp: parseFloat(coldest.avg_temperature) },
        rainiest_city: { city: rainiest.city, total_precipitation_mm: parseFloat(rainiest.total_precipitation) },
        most_heatwave_days: { city: mostHeatwaves.city, heatwave_days: parseInt(mostHeatwaves.heatwave_days, 10) }
      },
      comparison_table: rows.map(r => ({
        city: r.city,
        elevation_meters: parseFloat(r.elevation),
        avg_temperature_celsius: parseFloat(r.avg_temperature),
        min_temperature_celsius: parseFloat(r.min_temperature),
        max_temperature_celsius: parseFloat(r.max_temperature),
        annual_temp_swing_celsius: parseFloat(r.overall_temp_swing),
        avg_daily_diurnal_range_celsius: parseFloat(r.avg_daily_diurnal_range),
        total_precipitation_mm: parseFloat(r.total_precipitation),
        rainy_days_count: parseInt(r.rainy_days, 10),
        heatwave_days_count: parseInt(r.heatwave_days, 10),
        avg_wind_speed_kmh: parseFloat(r.avg_wind_speed)
      })),
      monthly_comparison: monthlyComparison
    });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
