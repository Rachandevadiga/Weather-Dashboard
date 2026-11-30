/**
 * WeatherPulse - Unified Database Adapter
 * 
 * Provides an asynchronous, resilient database interface.
 * Defaults to PostgreSQL if reachable, with automatic graceful fallback
 * to the embedded SQLite database (data/weather.db).
 */

const path = require('path');
const sqlite3 = require('sqlite3').verbose();
const { Pool } = require('pg');
require('dotenv').config();

const SQLITE_PATH = path.resolve(__dirname, '../data/weather.db');

// PostgreSQL Configuration
const pgConfig = {
  host: process.env.PG_HOST || 'localhost',
  port: parseInt(process.env.PG_PORT || '5432', 10),
  user: process.env.PG_USER || 'postgres',
  password: process.env.PG_PASSWORD || '',
  database: process.env.PG_DATABASE || 'weather_db',
  connectionTimeoutMillis: 2000,
  max: 10
};

let activeEngine = 'sqlite'; // 'postgres' | 'sqlite'
let pgPool = null;
let sqliteDb = null;

// Initialize SQLite connection
function initSqlite() {
  if (!sqliteDb) {
    sqliteDb = new sqlite3.Database(SQLITE_PATH, sqlite3.OPEN_READONLY, (err) => {
      if (err) {
        console.error(`[DB] Failed to connect to SQLite at ${SQLITE_PATH}:`, err.message);
      } else {
        console.log(`[DB] Connected to SQLite database: ${SQLITE_PATH}`);
      }
    });
  }
  return sqliteDb;
}

// Check and initialize Database connection
async function initDb() {
  // Check if force SQLite is set
  if (process.env.DB_ENGINE === 'sqlite') {
    activeEngine = 'sqlite';
    initSqlite();
    return;
  }

  // Attempt PostgreSQL connection
  try {
    const testPool = new Pool(pgConfig);
    const client = await testPool.connect();
    await client.query('SELECT 1');
    client.release();
    pgPool = testPool;
    activeEngine = 'postgres';
    console.log(`[DB] Connected to PostgreSQL (${pgConfig.host}:${pgConfig.port}/${pgConfig.database})`);
  } catch (err) {
    console.warn(`[DB] PostgreSQL unreachable (${err.message}). Falling back to SQLite.`);
    activeEngine = 'sqlite';
    initSqlite();
  }
}

// Unified query executor returning { rows }
async function query(text, params = []) {
  if (!pgPool && !sqliteDb) {
    await initDb();
  }

  if (activeEngine === 'postgres' && pgPool) {
    try {
      const res = await pgPool.query(text, params);
      return { rows: res.rows };
    } catch (err) {
      console.error('[DB] PostgreSQL query failed, switching to SQLite fallback:', err.message);
      activeEngine = 'sqlite';
      initSqlite();
      // Retry via SQLite
      return querySqlite(text, params);
    }
  } else {
    return querySqlite(text, params);
  }
}

// Helper to execute query on SQLite
function querySqlite(sql, params = []) {
  return new Promise((resolve, reject) => {
    if (!sqliteDb) {
      initSqlite();
    }

    // Adapt table name: PostgreSQL uses 'weather_daily', SQLite uses 'weather'
    let adaptedSql = sql.replace(/\bweather_daily\b/gi, 'weather');

    // Adapt parameter placeholders: PostgreSQL uses $1, $2; SQLite uses ?
    // Replace $1, $2, etc., with ?
    adaptedSql = adaptedSql.replace(/\$\d+/g, '?');

    sqliteDb.all(adaptedSql, params, (err, rows) => {
      if (err) {
        return reject(err);
      }
      resolve({ rows: rows || [] });
    });
  });
}

// Database status helper for health check endpoint
function getDbStatus() {
  return {
    engine: activeEngine,
    database: activeEngine === 'postgres' ? pgConfig.database : path.basename(SQLITE_PATH),
    location: activeEngine === 'postgres' ? `${pgConfig.host}:${pgConfig.port}` : SQLITE_PATH
  };
}

module.exports = {
  query,
  initDb,
  getDbStatus
};
