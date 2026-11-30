# 🌤️ WeatherPulse — City Weather Intelligence Dashboard

> End-to-end analytics project: Python ETL → Node.js API → Power BI Dashboard → AWS Cloud

## 🏗️ Architecture

```
Open-Meteo API ──→ Python ETL (Pandas + NumPy) ──→ SQLite / PostgreSQL / CSV
                                                          │
                              ┌────────────────────────────┤
                              ▼                            ▼
                     Node.js REST API              Power BI Dashboard
                     (Express.js)                  (3-page .pbix)
                              │                            │
                     ┌────────┘                            │
                     ▼                                     ▼
                  AWS EC2                        Connected to live API
                  (live API)                     or local CSV import
                              
         AWS Lambda (serverless ETL) ──→ AWS S3 (cloud storage)
```

## 📁 Project Structure

```
weather-dashboard/
├── etl/                          ← Phase 1: Python ETL Pipeline
│   ├── extract.py                   Fetch data from Open-Meteo API
│   ├── transform.py                 Clean + enrich with Pandas & NumPy
│   ├── load.py                      Save to PostgreSQL / SQLite / CSV
│   ├── pipeline.py                  Orchestrates Extract → Transform → Load
│   └── requirements.txt
│
├── data/
│   ├── raw/                      ← Raw JSON responses (5 cities)
│   ├── cleaned/                  ← Cleaned CSV for Power BI
│   └── weather.db                ← SQLite database
│
├── api/                          ← Phase 2: Node.js REST API
│   ├── server.js                    Express server with CORS + logging
│   ├── db.js                        Unified PostgreSQL / SQLite adapter
│   ├── routes/
│   │   ├── cities.js                GET /api/cities
│   │   ├── trends.js                GET /api/trends?city=Mumbai
│   │   ├── compare.js               GET /api/compare?cities=Mumbai,Delhi
│   │   └── summary.js               GET /api/summary
│   └── package.json
│
├── powerbi/                      ← Phase 3: Power BI Dashboard
│   ├── weather_dashboard.pbix       3-page interactive dashboard
│   ├── dax_measures.dax             DAX measure definitions
│   ├── power_query.m                Power Query M transformation scripts
│   ├── weather_theme.json           Custom Weather Intelligence theme
│   └── dashboard_blueprint.md       Visual layout reference
│
├── aws/                          ← Phase 4: AWS Cloud Deployment
│   ├── lambda_etl.py                Serverless ETL (runs on AWS Lambda)
│   ├── lambda_requirements.txt      Lambda Python dependencies
│   ├── package_lambda.sh            Build Lambda deployment .zip
│   ├── s3_upload.py                 Upload local data to S3 bucket
│   ├── ec2_setup.sh                 Automated EC2 server provisioning
│   ├── ec2_security_group.json      Firewall rules reference
│   ├── deploy_notes.md              Complete step-by-step deployment guide
│   └── iam_policies/
│       ├── lambda_s3_policy.json        Lambda S3 + CloudWatch permissions
│       ├── lambda_trust_policy.json     Lambda trust relationship
│       └── ec2_s3_readonly_policy.json  EC2 read-only S3 access
│
├── tests/                        ← Unit tests for ETL pipeline
│   ├── test_extract.py
│   ├── test_transform.py
│   ├── test_load.py
│   └── test_pipeline.py
│
├── notebooks/                    ← Jupyter notebooks (exploration)
├── project-plan.md               ← Full project implementation plan
├── .gitignore
└── README.md                     ← This file
```

## 🚀 Quick Start

### Phase 1: Run the ETL Pipeline

```bash
cd weather-dashboard
pip install -r etl/requirements.txt
python etl/pipeline.py
```

This fetches weather data for 5 Indian cities (Bangalore, Chennai, Mumbai, Delhi, Hyderabad), cleans and enriches it with Pandas & NumPy, and saves it to SQLite + CSV.

### Phase 2: Start the REST API

```bash
cd api
npm install
node server.js
```

API endpoints:
| Endpoint | Description |
|---|---|
| `GET /api/health` | Health check + DB status |
| `GET /api/cities` | List all cities with metadata |
| `GET /api/trends?city=Mumbai` | Daily weather trends for a city |
| `GET /api/compare?cities=Mumbai,Delhi` | Side-by-side city comparison |
| `GET /api/summary` | Global KPIs, champions, extremes |

### Phase 3: Open Power BI Dashboard

Open `powerbi/weather_dashboard.pbix` in Power BI Desktop. The dashboard has 3 pages:
1. **Overview** — Map, KPI cards, annual temperature comparison
2. **City Deep Dive** — Single-city drill-down with monthly trends
3. **City Comparator** — Multi-city scatter plots and ranked tables

### Phase 4: Deploy to AWS

See [`aws/deploy_notes.md`](aws/deploy_notes.md) for the complete step-by-step guide covering:
- **S3** — Upload data to cloud storage
- **Lambda** — Serverless ETL with scheduled execution
- **EC2** — Host the live API
- **IAM** — Secure access with role-based permissions
- **CloudWatch** — Monitor Lambda logs

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Data Extraction | Python `requests`, Open-Meteo API |
| Data Processing | Pandas, NumPy |
| Database | PostgreSQL (primary), SQLite (backup) |
| REST API | Node.js, Express.js |
| Visualisation | Power BI Desktop, DAX |
| Cloud Storage | AWS S3 |
| Serverless ETL | AWS Lambda + EventBridge |
| Cloud Hosting | AWS EC2 (t2.micro) |
| Process Manager | PM2 |
| Monitoring | AWS CloudWatch |

## 📊 Data Features

The ETL pipeline engineers these analytics features:

| Feature | Formula | Purpose |
|---|---|---|
| `temp_range` | max − min | Daily temperature volatility |
| `temperature_mean` | (max + min) / 2 | Average daily temperature |
| `feels_like_category` | NumPy conditional (Hot/Mild/Cold) | Categorisation |
| `is_rainy_day` | precipitation > 1mm | Boolean flag |
| `rolling_7d_avg_temp` | 7-day rolling mean | Smoothed trend |
| `season` | Month + hemisphere logic | Seasonal analysis |
| `heatwave_flag` | Temp > 95th percentile per city | Anomaly detection |

## 📄 License

MIT
