/**
 * WeatherPulse API - Automated Test Suite
 * 
 * Verifies all 16 endpoint behavior cases and HTTP response schemas:
 * 1. GET / (API Discovery)
 * 2. GET /api/health (Database health & uptime)
 * 3. GET /api/cities (List 5 cities with geo & stats)
 * 4. GET /api/cities/:city (Single city profile)
 * 5. GET /api/cities/:city (404 for unknown city)
 * 6. GET /api/trends?city=Mumbai (Daily series 366 days)
 * 7. GET /api/trends?city=Mumbai&granularity=monthly (12 months breakdown)
 * 8. GET /api/trends?city=Delhi&season=Summer (Season filtered trends)
 * 9. GET /api/trends (400 validation on missing city)
 * 10. GET /api/trends?city=UnknownCity (404 on invalid city)
 * 11. GET /api/compare?cities=Mumbai,Delhi (2-city side-by-side)
 * 12. GET /api/compare?cities=Mumbai,Delhi,Bangalore (3-city comparison)
 * 13. GET /api/compare?cities=Mumbai (400 on single city)
 * 14. GET /api/compare (400 on missing parameter)
 * 15. GET /api/summary (Global KPIs, champions, extremes, seasonal)
 * 16. GET /api/unknown (Global 404 handler)
 */

const http = require('http');
const app = require('./server');

const TEST_PORT = 3100;
let passed = 0;
let failed = 0;

function request(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (res) => {
      let rawData = '';
      res.on('data', chunk => rawData += chunk);
      res.on('end', () => {
        try {
          const body = JSON.parse(rawData);
          resolve({ status: res.statusCode, headers: res.headers, body });
        } catch (e) {
          resolve({ status: res.statusCode, headers: res.headers, raw: rawData });
        }
      });
    }).on('error', reject);
  });
}

function assert(description, condition, details = '') {
  if (condition) {
    console.log(`  ✅ PASS: ${description}`);
    passed++;
  } else {
    console.error(`  ❌ FAIL: ${description} - ${details}`);
    failed++;
  }
}

async function runTests() {
  console.log('\n======================================================');
  console.log('🧪 Running WeatherPulse REST API Automated Test Suite');
  console.log('======================================================\n');

  const server = app.listen(TEST_PORT, async () => {
    try {
      const base = `http://localhost:${TEST_PORT}`;

      // 1. Root Discovery
      console.log('Test Group 1: Core System & Health');
      const rootRes = await request(`${base}/`);
      assert('GET / returns 200 with online status', rootRes.status === 200 && rootRes.body.status === 'online');

      // 2. Health Check
      const healthRes = await request(`${base}/api/health`);
      assert('GET /api/health returns 200 with healthy DB', healthRes.status === 200 && healthRes.body.status === 'healthy' && Boolean(healthRes.body.database.engine));

      // 3. Cities List
      console.log('\nTest Group 2: Cities Endpoints (/api/cities)');
      const citiesRes = await request(`${base}/api/cities`);
      assert('GET /api/cities returns 200 and exactly 5 cities', citiesRes.status === 200 && citiesRes.body.count === 5);
      assert('GET /api/cities includes valid coordinates and stats', Boolean(citiesRes.body.cities[0].coordinates.latitude) && Boolean(citiesRes.body.cities[0].annual_stats.avg_temperature_celsius));

      // 4. Single City
      const cityRes = await request(`${base}/api/cities/Mumbai`);
      assert('GET /api/cities/Mumbai returns 200 for Mumbai', cityRes.status === 200 && cityRes.body.city === 'Mumbai');
      assert('GET /api/cities/Mumbai includes climate profile', cityRes.body.climate_profile.avg_temp > 20);

      // 5. Single City 404
      const city404Res = await request(`${base}/api/cities/NonExistentCity`);
      assert('GET /api/cities/NonExistentCity returns 404', city404Res.status === 404 && city404Res.body.success === false);

      // 6. Trends Daily
      console.log('\nTest Group 3: Trends Endpoints (/api/trends)');
      const trendsDailyRes = await request(`${base}/api/trends?city=Mumbai`);
      assert('GET /api/trends?city=Mumbai returns 366 leap year days', trendsDailyRes.status === 200 && trendsDailyRes.body.total_records === 366);
      assert('GET /api/trends daily item includes rolling 7d avg and heatwave flag', trendsDailyRes.body.data[0].temperature.rolling_7d_avg !== undefined && typeof trendsDailyRes.body.data[0].heatwave_flag === 'boolean');

      // 7. Trends Monthly
      const trendsMonthlyRes = await request(`${base}/api/trends?city=Mumbai&granularity=monthly`);
      assert('GET /api/trends?city=Mumbai&granularity=monthly returns 12 months', trendsMonthlyRes.status === 200 && trendsMonthlyRes.body.total_months === 12);

      // 8. Trends Season Filtered
      const trendsSeasonRes = await request(`${base}/api/trends?city=Delhi&season=Summer`);
      assert('GET /api/trends?city=Delhi&season=Summer filters correctly', trendsSeasonRes.status === 200 && trendsSeasonRes.body.total_records === 92);

      // 9. Trends Missing Param 400
      const trendsMissingRes = await request(`${base}/api/trends`);
      assert('GET /api/trends without city returns 400', trendsMissingRes.status === 400 && trendsMissingRes.body.error === 'Missing Required Parameter');

      // 10. Trends City Not Found 404
      const trends404Res = await request(`${base}/api/trends?city=FakeCity`);
      assert('GET /api/trends with unknown city returns 404', trends404Res.status === 404 && trends404Res.body.error === 'City Not Found');

      // 11. Compare 2 Cities
      console.log('\nTest Group 4: Compare Endpoints (/api/compare)');
      const compare2Res = await request(`${base}/api/compare?cities=Mumbai,Delhi`);
      assert('GET /api/compare?cities=Mumbai,Delhi returns 200 with 2 cities', compare2Res.status === 200 && compare2Res.body.cities_compared.length === 2);
      assert('GET /api/compare contains highlights and monthly comparison', Boolean(compare2Res.body.highlights.hottest_city) && Boolean(compare2Res.body.monthly_comparison['1']));

      // 12. Compare 3 Cities
      const compare3Res = await request(`${base}/api/compare?cities=Mumbai,Delhi,Bangalore`);
      assert('GET /api/compare with 3 cities returns 3 entries in comparison table', compare3Res.status === 200 && compare3Res.body.comparison_table.length === 3);

      // 13. Compare Insufficient Cities 400
      const compareSingleRes = await request(`${base}/api/compare?cities=Mumbai`);
      assert('GET /api/compare with 1 city returns 400', compareSingleRes.status === 400 && compareSingleRes.body.error === 'Insufficient Cities');

      // 14. Compare Missing Parameter 400
      const compareMissingRes = await request(`${base}/api/compare`);
      assert('GET /api/compare with no query params returns 400', compareMissingRes.status === 400 && compareMissingRes.body.error === 'Missing Required Parameter');

      // 15. Summary
      console.log('\nTest Group 5: Summary & Global Analytics (/api/summary)');
      const summaryRes = await request(`${base}/api/summary`);
      assert('GET /api/summary returns 200 with 5 cities and 1830 records analyzed', summaryRes.status === 200 && summaryRes.body.metadata.total_cities === 5 && summaryRes.body.metadata.total_records_analyzed === 1830);
      assert('GET /api/summary provides KPI highlights, champions, and historical extremes', Boolean(summaryRes.body.kpi_highlights.network_avg_temperature_celsius) && Boolean(summaryRes.body.city_champions.hottest_city) && Boolean(summaryRes.body.historical_extremes_2024.highest_temperature));

      // 16. Global 404
      console.log('\nTest Group 6: Error Handling');
      const unknownRes = await request(`${base}/api/non-existent-route`);
      assert('GET /api/non-existent-route returns 404 with error message', unknownRes.status === 404 && unknownRes.body.error === 'Not Found');

      console.log('\n======================================================');
      console.log(`📊 Test Results: ${passed} passed, ${failed} failed`);
      console.log('======================================================\n');

      if (failed > 0) {
        process.exit(1);
      }
    } catch (err) {
      console.error('Fatal test error:', err);
      process.exit(1);
    } finally {
      server.close();
      process.exit(0);
    }
  });
}

runTests();
