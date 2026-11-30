/**
 * WeatherPulse - Trends API Route
 * 
 * Endpoints:
 * - GET /api/trends?city=Mumbai
 *   Query Parameters:
 *   - city (required): Name of city (e.g. Mumbai, Delhi, Bangalore)
 *   - granularity (optional): 'daily' (default) or 'monthly'
 *   - season (optional): Filter by season ('Winter', 'Summer', 'Monsoon', 'Post-Monsoon')
 *   - start_date (optional): 'YYYY-MM-DD'
 *   - end_date (optional): 'YYYY-MM-DD'
 */

const express = require('express');
const router = express.Router();
const db = require('../db');

router.get('/', async (req, res, next) => {
  try {
    const { city, granularity = 'daily', season, start_date, end_date } = req.query;

    if (!city) {
      return res.status(400).json({
        success: false,
        error: 'Missing Required Parameter',
        message: "The query parameter 'city' is required. Example: /api/trends?city=Mumbai"
      });
    }

    // Check if city exists
    const checkSql = `SELECT COUNT(*) AS cnt FROM weather_daily WHERE LOWER(city) = LOWER($1);`;
    const checkRes = await db.query(checkSql, [city.trim()]);
    if (parseInt(checkRes.rows[0].cnt, 10) === 0) {
      return res.status(404).json({
        success: false,
        error: 'City Not Found',
        message: `City '${city}' not found in the database. Use /api/cities for available cities.`
      });
    }

    if (granularity.toLowerCase() === 'monthly') {
      // Monthly aggregation
      let whereClauses = ['LOWER(city) = LOWER($1)'];
      let params = [city.trim()];

      if (season) {
        params.push(season);
        whereClauses.push(`LOWER(season) = LOWER($${params.length})`);
      }

      const monthlySql = `
        SELECT 
          city,
          year,
          month,
          ROUND(AVG(temperature_mean), 2) AS avg_temp,
          ROUND(MIN(temperature_min), 2) AS min_temp,
          ROUND(MAX(temperature_max), 2) AS max_temp,
          ROUND(SUM(precipitation), 2) AS total_precipitation,
          ROUND(AVG(wind_speed_max), 2) AS avg_wind_speed,
          SUM(CASE WHEN is_rainy_day = 1 OR is_rainy_day = true THEN 1 ELSE 0 END) AS rainy_days,
          SUM(CASE WHEN heatwave_flag = 1 OR heatwave_flag = true THEN 1 ELSE 0 END) AS heatwave_days,
          COUNT(*) AS recorded_days
        FROM weather_daily
        WHERE ${whereClauses.join(' AND ')}
        GROUP BY city, year, month
        ORDER BY month ASC;
      `;

      const monthlyResult = await db.query(monthlySql, params);

      return res.json({
        success: true,
        city: city.trim(),
        granularity: 'monthly',
        total_months: monthlyResult.rows.length,
        trends: monthlyResult.rows.map(r => ({
          year: parseInt(r.year, 10),
          month: parseInt(r.month, 10),
          avg_temp_celsius: parseFloat(r.avg_temp),
          min_temp_celsius: parseFloat(r.min_temp),
          max_temp_celsius: parseFloat(r.max_temp),
          total_precipitation_mm: parseFloat(r.total_precipitation),
          avg_wind_speed_kmh: parseFloat(r.avg_wind_speed),
          rainy_days: parseInt(r.rainy_days || 0, 10),
          heatwave_days: parseInt(r.heatwave_days || 0, 10),
          days_in_month: parseInt(r.recorded_days, 10)
        }))
      });
    }

    // Daily trends (default)
    let whereClauses = ['LOWER(city) = LOWER($1)'];
    let params = [city.trim()];

    if (start_date) {
      params.push(start_date);
      whereClauses.push(`date >= $${params.length}`);
    }

    if (end_date) {
      params.push(end_date);
      whereClauses.push(`date <= $${params.length}`);
    }

    if (season) {
      params.push(season);
      whereClauses.push(`LOWER(season) = LOWER($${params.length})`);
    }

    const dailySql = `
      SELECT 
        date,
        day_name,
        season,
        temperature_max,
        temperature_min,
        temperature_mean,
        temp_range,
        feels_like_category,
        precipitation,
        is_rainy_day,
        wind_speed_max,
        rolling_7d_avg_temp,
        heatwave_flag
      FROM weather_daily
      WHERE ${whereClauses.join(' AND ')}
      ORDER BY date ASC;
    `;

    const result = await db.query(dailySql, params);

    res.json({
      success: true,
      city: city.trim(),
      granularity: 'daily',
      total_records: result.rows.length,
      filters_applied: {
        season: season || null,
        start_date: start_date || null,
        end_date: end_date || null
      },
      data: result.rows.map(row => ({
        date: row.date,
        day_name: row.day_name,
        season: row.season,
        temperature: {
          max: parseFloat(row.temperature_max),
          min: parseFloat(row.temperature_min),
          mean: parseFloat(row.temperature_mean),
          range: parseFloat(row.temp_range),
          rolling_7d_avg: parseFloat(row.rolling_7d_avg_temp),
          feels_like: row.feels_like_category
        },
        precipitation_mm: parseFloat(row.precipitation),
        is_rainy_day: Boolean(row.is_rainy_day === 1 || row.is_rainy_day === true || row.is_rainy_day === '1'),
        wind_speed_kmh: parseFloat(row.wind_speed_max),
        heatwave_flag: Boolean(row.heatwave_flag === 1 || row.heatwave_flag === true || row.heatwave_flag === '1')
      }))
    });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
