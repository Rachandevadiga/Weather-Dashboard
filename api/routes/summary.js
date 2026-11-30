/**
 * WeatherPulse - Summary & Analytics API Route
 * 
 * Endpoints:
 * - GET /api/summary -> Global KPI metrics, network-wide weather extremes, seasonal trends, and ranked city performance.
 */

const express = require('express');
const router = express.Router();
const db = require('../db');

router.get('/', async (req, res, next) => {
  try {
    // 1. Dataset overview
    const overviewSql = `
      SELECT 
        COUNT(DISTINCT city) AS total_cities,
        COUNT(*) AS total_records,
        MIN(date) AS start_date,
        MAX(date) AS end_date,
        ROUND(AVG(temperature_mean), 2) AS network_avg_temp,
        ROUND(SUM(precipitation), 2) AS total_precipitation_all_cities,
        SUM(CASE WHEN heatwave_flag = 1 OR heatwave_flag = true THEN 1 ELSE 0 END) AS total_heatwave_days,
        SUM(CASE WHEN is_rainy_day = 1 OR is_rainy_day = true THEN 1 ELSE 0 END) AS total_rainy_days
      FROM weather_daily;
    `;
    const overviewRes = await db.query(overviewSql);
    const overview = overviewRes.rows[0];

    // 2. City Annual Rankings
    const cityRankingsSql = `
      SELECT 
        city,
        latitude,
        longitude,
        ROUND(AVG(temperature_mean), 2) AS avg_temp,
        ROUND(MIN(temperature_min), 2) AS min_temp,
        ROUND(MAX(temperature_max), 2) AS max_temp,
        ROUND(SUM(precipitation), 2) AS total_precipitation,
        ROUND(AVG(wind_speed_max), 2) AS avg_wind_speed,
        SUM(CASE WHEN heatwave_flag = 1 OR heatwave_flag = true THEN 1 ELSE 0 END) AS heatwave_days,
        SUM(CASE WHEN is_rainy_day = 1 OR is_rainy_day = true THEN 1 ELSE 0 END) AS rainy_days
      FROM weather_daily
      GROUP BY city, latitude, longitude
      ORDER BY avg_temp DESC;
    `;
    const cityRankingsRes = await db.query(cityRankingsSql);
    const cityList = cityRankingsRes.rows;

    // 3. Absolute Single-Day Extremes
    const maxTempDaySql = `
      SELECT city, date, temperature_max 
      FROM weather_daily 
      ORDER BY temperature_max DESC 
      LIMIT 1;
    `;
    const minTempDaySql = `
      SELECT city, date, temperature_min 
      FROM weather_daily 
      ORDER BY temperature_min ASC 
      LIMIT 1;
    `;
    const maxRainDaySql = `
      SELECT city, date, precipitation 
      FROM weather_daily 
      ORDER BY precipitation DESC 
      LIMIT 1;
    `;
    const maxWindDaySql = `
      SELECT city, date, wind_speed_max 
      FROM weather_daily 
      ORDER BY wind_speed_max DESC 
      LIMIT 1;
    `;

    const [maxTempRes, minTempRes, maxRainRes, maxWindRes] = await Promise.all([
      db.query(maxTempDaySql),
      db.query(minTempDaySql),
      db.query(maxRainDaySql),
      db.query(maxWindDaySql)
    ]);

    // 4. Seasonal Aggregation
    const seasonalSql = `
      SELECT 
        season,
        ROUND(AVG(temperature_mean), 2) AS avg_temp,
        ROUND(SUM(precipitation), 2) AS total_precipitation,
        SUM(CASE WHEN heatwave_flag = 1 OR heatwave_flag = true THEN 1 ELSE 0 END) AS heatwave_days,
        SUM(CASE WHEN is_rainy_day = 1 OR is_rainy_day = true THEN 1 ELSE 0 END) AS rainy_days
      FROM weather_daily
      GROUP BY season
      ORDER BY avg_temp DESC;
    `;
    const seasonalRes = await db.query(seasonalSql);

    // Derived champions
    const hottestCity = [...cityList].sort((a, b) => parseFloat(b.avg_temp) - parseFloat(a.avg_temp))[0];
    const coldestCity = [...cityList].sort((a, b) => parseFloat(a.avg_temp) - parseFloat(b.avg_temp))[0];
    const rainiestCity = [...cityList].sort((a, b) => parseFloat(b.total_precipitation) - parseFloat(a.total_precipitation))[0];
    const windiestCity = [...cityList].sort((a, b) => parseFloat(b.avg_wind_speed) - parseFloat(a.avg_wind_speed))[0];

    res.json({
      success: true,
      metadata: {
        total_cities: parseInt(overview.total_cities, 10),
        total_records_analyzed: parseInt(overview.total_records, 10),
        date_range: {
          start: overview.start_date,
          end: overview.end_date
        },
        generated_at: new Date().toISOString()
      },
      kpi_highlights: {
        network_avg_temperature_celsius: parseFloat(overview.network_avg_temp),
        total_rainfall_recorded_mm: parseFloat(overview.total_precipitation_all_cities),
        total_heatwave_days_network: parseInt(overview.total_heatwave_days, 10),
        total_rainy_days_network: parseInt(overview.total_rainy_days, 10)
      },
      city_champions: {
        hottest_city: {
          city: hottestCity.city,
          avg_annual_temp_celsius: parseFloat(hottestCity.avg_temp)
        },
        coldest_city: {
          city: coldestCity.city,
          avg_annual_temp_celsius: parseFloat(coldestCity.avg_temp)
        },
        rainiest_city: {
          city: rainiestCity.city,
          total_rainfall_mm: parseFloat(rainiestCity.total_precipitation)
        },
        windiest_city: {
          city: windiestCity.city,
          avg_wind_speed_kmh: parseFloat(windiestCity.avg_wind_speed)
        }
      },
      historical_extremes_2024: {
        highest_temperature: {
          value_celsius: parseFloat(maxTempRes.rows[0].temperature_max),
          city: maxTempRes.rows[0].city,
          date: maxTempRes.rows[0].date
        },
        lowest_temperature: {
          value_celsius: parseFloat(minTempRes.rows[0].temperature_min),
          city: minTempRes.rows[0].city,
          date: minTempRes.rows[0].date
        },
        heaviest_rainfall_single_day: {
          precipitation_mm: parseFloat(maxRainRes.rows[0].precipitation),
          city: maxRainRes.rows[0].city,
          date: maxRainRes.rows[0].date
        },
        fastest_wind_gust: {
          wind_speed_kmh: parseFloat(maxWindRes.rows[0].wind_speed_max),
          city: maxWindRes.rows[0].city,
          date: maxWindRes.rows[0].date
        }
      },
      seasonal_trends: seasonalRes.rows.map(s => ({
        season: s.season,
        avg_temp_celsius: parseFloat(s.avg_temp),
        total_precipitation_mm: parseFloat(s.total_precipitation),
        heatwave_days: parseInt(s.heatwave_days, 10),
        rainy_days: parseInt(s.rainy_days, 10)
      })),
      cities_summary: cityList.map(c => ({
        city: c.city,
        coordinates: {
          latitude: parseFloat(c.latitude),
          longitude: parseFloat(c.longitude)
        },
        avg_temp: parseFloat(c.avg_temp),
        min_temp: parseFloat(c.min_temp),
        max_temp: parseFloat(c.max_temp),
        total_precipitation_mm: parseFloat(c.total_precipitation),
        heatwave_days: parseInt(c.heatwave_days, 10),
        rainy_days: parseInt(c.rainy_days, 10),
        avg_wind_speed_kmh: parseFloat(c.avg_wind_speed)
      }))
    });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
