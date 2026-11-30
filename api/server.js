/**
 * WeatherPulse - Main Express Server
 * 
 * Production-ready REST API server delivering processed weather intelligence.
 * Includes CORS support, request logging, database health check, and modular routing.
 */

const express = require('express');
const cors = require('cors');
require('dotenv').config();

const { initDb, getDbStatus } = require('./db');

const app = express();
const PORT = process.env.PORT || 3000;

// 1. Global Middleware
app.use(cors()); // Allow cross-origin requests from frontend and Power BI
app.use(express.json()); // Parse incoming JSON request bodies

// 2. Request Logging Middleware
app.use((req, res, next) => {
  const start = Date.now();
  res.on('finish', () => {
    const duration = Date.now() - start;
    console.log(`[API] ${req.method} ${req.originalUrl} -> ${res.statusCode} (${duration}ms)`);
  });
  next();
});

// 3. Root & Health Check Endpoints
app.get('/', (req, res) => {
  res.json({
    project: 'City Weather Intelligence API',
    version: '1.0.0',
    status: 'online',
    endpoints: {
      health: '/api/health',
      cities: '/api/cities',
      trends: '/api/trends?city=Mumbai',
      compare: '/api/compare?cities=Mumbai,Delhi',
      summary: '/api/summary'
    }
  });
});

app.get('/api/health', async (req, res) => {
  try {
    const dbStatus = getDbStatus();
    res.json({
      status: 'healthy',
      uptime: process.uptime(),
      timestamp: new Date().toISOString(),
      database: dbStatus
    });
  } catch (err) {
    res.status(500).json({ status: 'unhealthy', error: err.message });
  }
});

// 4. API Routes (Modular Routers)
app.use('/api/cities', require('./routes/cities'));
app.use('/api/trends', require('./routes/trends'));
app.use('/api/compare', require('./routes/compare'));
app.use('/api/summary', require('./routes/summary'));

// 5. 404 Route Not Found Handler
app.use((req, res) => {
  res.status(404).json({
    error: 'Not Found',
    message: `Endpoint ${req.method} ${req.originalUrl} does not exist.`
  });
});

// 6. Global 500 Error Handler
app.use((err, req, res, next) => {
  console.error('[API Error]:', err.stack || err);
  res.status(500).json({
    error: 'Internal Server Error',
    message: err.message || 'An unexpected error occurred.'
  });
});

// Start Server if run directly
if (require.main === module) {
  initDb().then(() => {
    app.listen(PORT, () => {
      console.log(`\n=================================================`);
      console.log(`🚀 WeatherPulse API is running on http://localhost:${PORT}`);
      console.log(`📋 Health Check: http://localhost:${PORT}/api/health`);
      console.log(`=================================================\n`);
    });
  });
}

module.exports = app;
