#!/bin/bash
# ============================================================
# WeatherPulse - EC2 Instance Setup Script
# ============================================================
#
# 🧠 What this does:
#   Runs on a fresh Amazon Linux 2023 / Ubuntu EC2 t2.micro instance
#   to install Node.js, clone the project, download the database from
#   S3, and start the WeatherPulse API as a background service.
#
# Usage:
#   1. SSH into your EC2 instance
#   2. Upload or paste this script
#   3. Run: chmod +x ec2_setup.sh && ./ec2_setup.sh
#
# ============================================================

set -euo pipefail  # Exit on error, undefined vars, pipe failures

echo "============================================================"
echo "🚀 WeatherPulse EC2 Setup — Starting"
echo "============================================================"

# ------------------------------------------------------------------
# CONFIGURATION — Edit these before running
# ------------------------------------------------------------------
S3_BUCKET="weatherpulse-data-demo"       # Your S3 bucket name
AWS_REGION="ap-south-1"                  # Your AWS region
APP_DIR="/home/ec2-user/weather-dashboard"
API_PORT=3000

# ------------------------------------------------------------------
# Step 1: System Updates & Dependencies
# ------------------------------------------------------------------
echo ""
echo ">>> [1/6] Updating system packages..."
sudo yum update -y 2>/dev/null || sudo apt-get update -y 2>/dev/null

# Install Node.js 18.x LTS
echo ""
echo ">>> [2/6] Installing Node.js 18.x LTS..."
if command -v dnf &>/dev/null; then
    # Amazon Linux 2023
    sudo dnf install -y nodejs npm git
elif command -v yum &>/dev/null; then
    # Amazon Linux 2
    curl -fsSL https://rpm.nodesource.com/setup_18.x | sudo bash -
    sudo yum install -y nodejs git
else
    # Ubuntu/Debian
    curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
    sudo apt-get install -y nodejs git
fi

echo "   Node.js version: $(node --version)"
echo "   npm version: $(npm --version)"

# Install PM2 globally for process management
echo ""
echo ">>> [3/6] Installing PM2 process manager..."
sudo npm install -g pm2

# ------------------------------------------------------------------
# Step 2: Set Up the Project
# ------------------------------------------------------------------
echo ""
echo ">>> [4/6] Setting up WeatherPulse API..."

# Create project directory
mkdir -p "$APP_DIR"
cd "$APP_DIR"

# If the project is in a git repo, clone it. Otherwise, create the structure.
# OPTION A: Clone from GitHub (uncomment and edit if you have a repo)
# git clone https://github.com/YOUR_USERNAME/weather-dashboard.git .

# OPTION B: Create the API structure manually (default)
mkdir -p api/routes data

# Create package.json
cat > api/package.json << 'PACKAGE_EOF'
{
  "name": "weather-pulse-api",
  "version": "1.0.0",
  "description": "High-performance REST API for City Weather Intelligence Dashboard",
  "main": "server.js",
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "cors": "^2.8.5",
    "dotenv": "^16.4.5",
    "express": "^4.19.2",
    "pg": "^8.12.0",
    "sqlite3": "^5.1.7"
  }
}
PACKAGE_EOF

echo "   NOTE: You need to copy your API source files (server.js, db.js, routes/) to $APP_DIR/api/"
echo "   Use 'scp' from your local machine, or clone from your GitHub repository."

# ------------------------------------------------------------------
# Step 3: Download Database from S3
# ------------------------------------------------------------------
echo ""
echo ">>> [5/6] Downloading weather database from S3..."

# AWS CLI comes pre-installed on Amazon Linux instances
aws s3 cp "s3://${S3_BUCKET}/db/weather.db" "$APP_DIR/data/weather.db" --region "$AWS_REGION"
echo "   ✅ Downloaded weather.db from S3"

# Also download the cleaned CSV
aws s3 cp "s3://${S3_BUCKET}/cleaned/weather_clean.csv" "$APP_DIR/data/cleaned/weather_clean.csv" --region "$AWS_REGION" || true

# ------------------------------------------------------------------
# Step 4: Install Node Dependencies & Start API
# ------------------------------------------------------------------
echo ""
echo ">>> [6/6] Installing dependencies and starting API..."

cd "$APP_DIR/api"
npm install --production

# Create .env file for the API
cat > .env << ENV_EOF
PORT=${API_PORT}
DB_ENGINE=sqlite
NODE_ENV=production
ENV_EOF

# Start with PM2 (auto-restarts on crash, survives SSH disconnect)
pm2 start server.js --name "weatherpulse-api" --env production
pm2 save
pm2 startup  # Generates command to auto-start PM2 on boot

echo ""
echo "============================================================"
echo "🎉 WeatherPulse API is now running!"
echo ""
echo "   Local:    http://localhost:${API_PORT}"
echo "   Public:   http://<YOUR-EC2-PUBLIC-IP>:${API_PORT}"
echo ""
echo "   Test:     curl http://localhost:${API_PORT}/api/health"
echo "   Logs:     pm2 logs weatherpulse-api"
echo "   Restart:  pm2 restart weatherpulse-api"
echo "   Stop:     pm2 stop weatherpulse-api"
echo "============================================================"
