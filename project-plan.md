# 🌤️ City Weather Intelligence Dashboard — Implementation Plan

## Goal

Build a **portfolio-grade, end-to-end analytics project** that covers every skill in the analyst job description: Python, Pandas, NumPy, Node.js, JavaScript, Power BI, and AWS. The project pulls real historical weather data for a mix of **Indian + global cities**, runs it through an ETL pipeline, exposes it via a REST API, and visualises it in a Power BI dashboard — all deployed on AWS.

**Cities (your choice — a mix):**
- 🇮🇳 Mumbai, Delhi, Bangalore, Chennai, Hyderabad
- 🌍 London, Dubai, Tokyo, Sydney, New York

**Data source:** [Open-Meteo](https://open-meteo.com/) — 100% free, no API key needed, historical data available.

---

## User Review Required

> [!IMPORTANT]
> **Power BI Desktop** must be installed on your Windows PC. Download it free from [Microsoft Store](https://apps.microsoft.com/store/detail/power-bi-desktop/9NTXR16HNW1T) if you haven't already.

> [!IMPORTANT]
> **AWS Account** — We'll use the Free Tier. You'll need to create a free account at [aws.amazon.com](https://aws.amazon.com/free) if you don't have one. No credit card charges if you stay within free tier limits (which we will).

> [!NOTE]
> We will **explain every concept** as we write each file — you said you want deep understanding, so each file will come with a "🧠 What this means" section before we write code.

---

## Open Questions

> [!IMPORTANT]
> **Q: What folder do you want the project to live in?**
> For example: `r:\TEMP\weather-dashboard` or `C:\Users\racha\Projects\weather-dashboard`?
> (Once you approve this plan, I'll ask this before writing any files.)

---

## Project Folder Structure

```
weather-dashboard/
│
├── 📁 etl/                        ← Phase 1: Python ETL Pipeline
│   ├── extract.py                 ← Fetch data from Open-Meteo API
│   ├── transform.py               ← Clean + enrich with Pandas & NumPy
│   ├── load.py                    ← Save to SQLite database + CSV exports
│   ├── pipeline.py                ← Runs all 3 steps in order (main runner)
│   └── requirements.txt           ← Python dependencies
│
├── 📁 data/
│   ├── raw/                       ← Raw JSON responses from API
│   └── cleaned/                   ← Cleaned CSV files (Power BI reads these)
│
├── 📁 api/                        ← Phase 2: Node.js REST API
│   ├── server.js                  ← Main Express server
│   ├── routes/
│   │   ├── cities.js              ← /api/cities
│   │   ├── trends.js              ← /api/trends?city=Mumbai
│   │   └── compare.js             ← /api/compare?cities=Mumbai,London
│   ├── db.js                      ← SQLite connection helper
│   └── package.json
│
├── 📁 powerbi/
│   └── weather_dashboard.pbix     ← Power BI dashboard file
│
├── 📁 aws/
│   ├── lambda_etl.py              ← AWS Lambda version of the ETL
│   └── deploy_notes.md            ← Step-by-step AWS setup guide
│
└── README.md                      ← Full project write-up for GitHub
```

---

## Full Architecture

```mermaid
flowchart TD
    A["🌐 Open-Meteo API\nFree Historical Weather"] -->|HTTP GET| B

    subgraph Phase1["⚙️ Phase 1 — Python ETL"]
        B["extract.py\nFetch 1 year of data\nfor 10 cities"]
        B --> C["transform.py\nPandas: clean nulls, fix formats\nNumPy: stats, rolling averages"]
        C --> D["load.py\nSave to PostgreSQL (Primary)\n+ SQLite (Backup)\n+ Export cleaned CSVs"]
    end

    subgraph Phase2["🌐 Phase 2 — Node.js API"]
        D --> E["server.js\nExpress REST API\n(PostgreSQL + SQLite fallback)"]
        E --> F1["GET /api/cities"]
        E --> F2["GET /api/trends?city=X"]
        E --> F3["GET /api/compare"]
        E --> F4["GET /api/summary"]
    end

    subgraph Phase3["📊 Phase 3 — Power BI"]
        D -->|CSV files| G["Power BI Desktop\n3-page Dashboard"]
        F2 -->|REST connector| G
    end

    subgraph Phase4["☁️ Phase 4 — AWS"]
        H["S3 Bucket\nStore raw + cleaned CSVs"]
        I["Lambda Function\nRun ETL automatically"]
        J["EC2 Instance\nHost Node.js API live"]
        D --> H
        H --> I
        E --> J
    end
```

---

## Phase-by-Phase Plan

---

### ✅ Phase 1 — Python ETL Pipeline
**Timeline: Day 1–3**

#### Concepts you'll learn deeply:
- What an API is and how to call one with Python `requests`
- What a DataFrame is in Pandas
- How to clean messy data (nulls, wrong types, duplicates)
- What NumPy is used for (fast math on arrays)
- What SQLite is (a lightweight local database)

---

#### [NEW] `etl/extract.py`

Calls the Open-Meteo API for each city and saves raw JSON to `data/raw/`.

```python
# What it does:
# - Loops through 10 cities
# - For each city, calls Open-Meteo API for 1 year of daily data
# - Saves the raw response as city_name_raw.json

import requests, json, os

CITIES = {
    "Mumbai":    {"lat": 19.08, "lon": 72.88},
    "Delhi":     {"lat": 28.61, "lon": 77.21},
    "Bangalore": {"lat": 12.97, "lon": 77.59},
    "Chennai":   {"lat": 13.08, "lon": 80.27},
    "Hyderabad": {"lat": 17.38, "lon": 78.49},
    "London":    {"lat": 51.51, "lon": -0.13},
    "Dubai":     {"lat": 25.20, "lon": 55.27},
    "Tokyo":     {"lat": 35.68, "lon": 139.69},
    "Sydney":    {"lat": -33.87, "lon": 151.21},
    "New York":  {"lat": 40.71, "lon": -74.01},
}

def extract(city, lat, lon):
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": "2024-01-01", "end_date": "2024-12-31",
        "daily": ["temperature_2m_max","temperature_2m_min",
                  "precipitation_sum","windspeed_10m_max"],
        "timezone": "auto"
    }
    response = requests.get(url, params=params)
    return response.json()
```

---

#### [NEW] `etl/transform.py`

Takes raw JSON → Pandas DataFrame → clean, enrich, analyse.

```python
# Key Pandas operations you'll use:
# pd.DataFrame()       — create a table from the JSON
# df.isnull().sum()    — count missing values
# df.fillna()          — fill missing values
# df.groupby()         — group by month/season
# df['new_col'] = ...  — add computed columns

# Key NumPy operations:
# np.mean(), np.std()  — statistics
# np.where()           — conditional column creation
# np.percentile()      — find thresholds (e.g. heatwave days)
```

**New columns we'll engineer (feature engineering):**
| New Column | Formula | Why |
|---|---|---|
| `temp_range` | `max - min` | Volatility indicator |
| `feels_like_category` | NumPy `where` on max temp | Hot / Mild / Cold |
| `is_rainy_day` | `precipitation > 1mm` | Boolean flag |
| `rolling_7d_avg_temp` | 7-day rolling mean | Smoothed trend |
| `season` | Based on month + hemisphere | Comparative analysis |
| `heatwave_flag` | Temp > 95th percentile | Anomaly detection |

---

#### [NEW] `etl/load.py`

Saves cleaned data to **PostgreSQL** (primary production database), **SQLite** (local offline backup), and **CSVs** (for Power BI Desktop).

```python
# Primary: PostgreSQL (weather_db -> table weather_daily)
# Backup/Fallback: SQLite (data/weather.db -> table weather)
# Visualisation: CSV (data/cleaned/weather_clean.csv)

load_to_postgres(df)
load_to_sqlite(df)
export_to_csv(df)
```

---

#### [NEW] `etl/requirements.txt`
```
requests==2.31.0
pandas>=2.2.0
numpy>=1.26.0
psycopg2-binary>=2.9.0
```

---

### ✅ Phase 2 — Node.js REST API
**Timeline: Day 4–6**

#### Concepts you'll learn deeply:
- What a REST API is and how HTTP verbs (GET) work
- Express.js routing — how URLs map to functions
- Async/await — handling asynchronous operations
- Query parameters (`?city=Mumbai`)
- Connecting a backend to a database (SQLite)
- JSON as a data-exchange format

---

#### [NEW] `api/server.js`
```javascript
const express = require('express');
const app = express();
const PORT = 3000;

// Routes (each in its own file for clean structure)
app.use('/api/cities',  require('./routes/cities'));
app.use('/api/trends',  require('./routes/trends'));
app.use('/api/compare', require('./routes/compare'));
app.use('/api/summary', require('./routes/summary'));

app.listen(PORT, () => console.log(`API running on http://localhost:${PORT}`));
```

**API Endpoints:**
| Endpoint | What it returns |
|---|---|
| `GET /api/cities` | List of all 10 cities with coordinates |
| `GET /api/summary` | Overall stats — hottest city, rainiest month, etc. |
| `GET /api/trends?city=Mumbai` | 12 months of daily weather for one city |
| `GET /api/compare?cities=Mumbai,London` | Side-by-side stats for 2+ cities |

---

### ✅ Phase 3 — Power BI Dashboard
**Timeline: Day 7–9**

#### Concepts you'll learn deeply:
- Connecting Power BI to a CSV data source
- Building relationships between tables
- DAX measures — calculated metrics
- Slicers — interactive filters
- Drill-through — click a city → see its details

---

**Dashboard Pages:**

#### Page 1 — 🌍 Global Overview
- World map with city bubbles (sized by avg temp)
- KPI cards: Hottest City · Coldest City · Rainiest City · Windiest City
- Bar chart: Annual avg temperature comparison (all cities)

#### Page 2 — 📈 City Deep Dive
- Slicer: Select any city
- Line chart: Monthly temperature trend (max/min/avg)
- Bar chart: Monthly rainfall
- Gauge: Heatwave days count
- Table: Monthly summary stats

#### Page 3 — 🔍 City Comparator
- Multi-select slicer: pick 2–4 cities
- Grouped bar: Temp comparison by month
- Scatter plot: Avg temp vs avg rainfall (each dot = one city)
- Table: Ranked stats side by side

---

**Key DAX Measures you'll write:**
```dax
Avg Temperature = AVERAGE(weather[temperature_max])

Heatwave Days = COUNTROWS(FILTER(weather, weather[heatwave_flag] = TRUE()))

Rainy Day % = 
  DIVIDE(
    COUNTROWS(FILTER(weather, weather[is_rainy_day] = TRUE())),
    COUNTROWS(weather)
  ) * 100
```

---

### ✅ Phase 4 — AWS Cloud Deployment ✅ COMPLETE
**Timeline: Day 10–14**

#### Concepts you'll learn deeply:
- S3 — object storage (like Google Drive for files)
- Lambda — serverless functions (run code without a server)
- EC2 — a virtual machine in the cloud
- IAM — users, roles, and permissions
- How to SSH into a server

---

**AWS Services Used (all Free Tier):**

| Service | What we use it for | Free Tier limit |
|---|---|---|
| **S3** | Store raw + cleaned CSVs | 5 GB free |
| **Lambda** | Run ETL pipeline on demand | 1M requests/month free |
| **EC2 t2.micro** | Host Node.js API live | 750 hours/month free |
| **IAM** | Secure access control | Always free |
| **CloudWatch** | Monitor logs | 5 GB free |

---

**Deployment flow:**
```mermaid
flowchart LR
    A["Run pipeline.py locally"] --> B["Upload CSVs to S3"]
    B --> C["Lambda reads S3\nand runs ETL"]
    C --> D["Cleaned CSVs back\nto S3"]
    D --> E["EC2 Node.js API\nreads from S3"]
    E --> F["Power BI connects\nto live API URL"]
```

---

## Verification Plan

### After Phase 1
- Run `python etl/pipeline.py` → no errors
- `data/cleaned/weather_clean.csv` exists and has 3,650 rows (10 cities × 365 days)
- Print shape, null counts, data types in terminal

### After Phase 2
- Run `node api/server.js`
- Open browser: `http://localhost:3000/api/cities` → returns JSON
- Test all 4 endpoints manually

### After Phase 3
- Power BI dashboard loads without errors
- All 3 pages render correctly
- Slicers filter data correctly

### After Phase 4
- API accessible at `http://<EC2-IP>:3000/api/summary`
- Lambda function logs visible in CloudWatch

---

## Interview Story (Once Built)

> *"I built a City Weather Intelligence Dashboard that ingests real historical weather data from the Open-Meteo API for 10 cities across India and globally. I wrote a Python ETL pipeline using Pandas for data cleaning and feature engineering — things like heatwave flags, rolling averages, and seasonal categorisation — and NumPy for statistical computations. I exposed the processed data through a Node.js Express REST API with four endpoints. For visualisation, I built a three-page Power BI dashboard with DAX measures, slicers, and drill-through navigation. Finally, I deployed the whole system on AWS using S3 for storage, Lambda for serverless ETL execution, and EC2 to host the live API."*

---

## Build Timeline

```mermaid
flowchart LR
    D1["Day 1-3\n⚙️ Python ETL\nextract → transform → load"] --> D2
    D2["Day 4-6\n🌐 Node.js API\n4 endpoints"] --> D3
    D3["Day 7-9\n📊 Power BI\n3-page dashboard"] --> D4
    D4["Day 10-14\n☁️ AWS\nS3 + Lambda + EC2"]
```

