# ☁️ Phase 4 — AWS Cloud Deployment Guide

> **WeatherPulse: City Weather Intelligence Dashboard**
> Complete step-by-step guide to deploy the entire project on AWS Free Tier.

---

## 🧠 What You'll Learn in This Phase

| Concept | What It Is | Why It Matters |
|---|---|---|
| **S3** | Object storage (like a cloud hard drive) | Store raw/cleaned data files in the cloud |
| **Lambda** | Serverless functions (run code without a server) | Automate ETL without paying for 24/7 servers |
| **EC2** | Virtual machine (a computer in the cloud) | Host the Node.js API so anyone can access it |
| **IAM** | Identity & Access Management (users + permissions) | Control who/what can access your AWS resources |
| **CloudWatch** | Monitoring & logging | See your Lambda logs, set up alerts |

---

## 📋 Prerequisites

Before starting, make sure you have:

- [x] **AWS Account** — [Sign up for Free Tier](https://aws.amazon.com/free) (no charges if you stay within limits)
- [x] **AWS CLI installed** — [Install guide](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)
- [x] **Phase 1–3 completed** — ETL pipeline, API, and Power BI dashboard all working locally

> [!IMPORTANT]
> **Free Tier Limits** (you will NOT exceed these with this project):
> | Service | Free Tier | Our Usage |
> |---|---|---|
> | S3 | 5 GB storage | ~1 MB total |
> | Lambda | 1M requests/month | A few manual runs |
> | EC2 t2.micro | 750 hrs/month for 12 months | 1 instance |
> | CloudWatch | 5 GB logs | Minimal |

---

## Step 0: Configure AWS CLI

> 🧠 **What is AWS CLI?**
> It's a command-line tool that lets you control AWS services from your terminal instead of clicking around the AWS website. Think of it as "git for AWS".

```bash
# Run this and enter your credentials when prompted
aws configure
```

It will ask for 4 things:

| Prompt | Where to Find It | Example |
|---|---|---|
| AWS Access Key ID | IAM Console → Users → Security Credentials | `AKIAIOSFODNN7EXAMPLE` |
| AWS Secret Access Key | Same place (shown only once at creation) | `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY` |
| Default region name | Pick the closest to you | `ap-south-1` (Mumbai) |
| Default output format | Leave default | `json` |

### How to Create Your Access Keys:

1. Go to [IAM Console](https://console.aws.amazon.com/iam/home)
2. Click **Users** → **Create user**
3. Name: `weatherpulse-admin`
4. Check **Provide user access to the AWS Management Console** (optional)
5. Click **Next** → **Attach policies directly**
6. Search and check: `AdministratorAccess` (for learning; in production you'd use least-privilege)
7. Click **Create user**
8. Click the user → **Security credentials** → **Create access key**
9. Choose **Command Line Interface (CLI)**
10. Copy and save both keys securely

> [!CAUTION]
> **NEVER commit your AWS keys to Git!** The `.gitignore` already blocks `.env` and `.aws/` files. If your keys leak, attackers can spin up thousands of servers and you'll get a massive bill.

---

## Step 1: Create S3 Bucket & Upload Data

> 🧠 **What is S3?**
> Amazon S3 (Simple Storage Service) is like Google Drive or Dropbox, but designed for programs to read/write files. You create a "bucket" (a named container) and put files in it. Each file gets a unique URL.

### Option A: Use the Python Upload Script (Recommended)

```bash
# Install boto3 (AWS SDK for Python)
pip install boto3

# Set your bucket name (must be globally unique!)
set S3_BUCKET_NAME=weatherpulse-data-yourname
set AWS_REGION=ap-south-1

# Run the upload script
python aws/s3_upload.py
```

### Option B: Use AWS CLI Manually

```bash
# 1. Create the bucket
aws s3 mb s3://weatherpulse-data-yourname --region ap-south-1

# 2. Upload raw JSON files
aws s3 sync data/raw/ s3://weatherpulse-data-yourname/raw/ --region ap-south-1

# 3. Upload cleaned CSV
aws s3 cp data/cleaned/weather_clean.csv s3://weatherpulse-data-yourname/cleaned/weather_clean.csv

# 4. Upload SQLite database
aws s3 cp data/weather.db s3://weatherpulse-data-yourname/db/weather.db
```

### Verify Upload:

```bash
# List everything in your bucket
aws s3 ls s3://weatherpulse-data-yourname/ --recursive --human-readable

# Expected output:
#   raw/bangalore_raw.json       (26.3 KB)
#   raw/chennai_raw.json         (26.4 KB)
#   raw/delhi_raw.json           (26.2 KB)
#   raw/hyderabad_raw.json       (26.3 KB)
#   raw/mumbai_raw.json          (26.4 KB)
#   cleaned/weather_clean.csv    (215.8 KB)
#   db/weather.db                (248.0 KB)
```

✅ **Checkpoint:** You should see 7 files in your S3 bucket.

---

## Step 2: Deploy Lambda ETL Function

> 🧠 **What is Lambda?**
> Instead of running `python etl/pipeline.py` manually on your laptop, Lambda lets AWS run it for you. You upload your Python code, and AWS gives you a "button" to run it anytime — or on a schedule (like "every day at 6 AM"). You don't pay for a server sitting idle; you only pay for the seconds your code runs.

### Step 2.1: Create the IAM Role for Lambda

Lambda needs *permission* to access S3 and write logs. We create a "role" (a set of permissions) that Lambda assumes when it runs.

```bash
# Create the IAM role
aws iam create-role \
    --role-name weatherpulse-lambda-role \
    --assume-role-policy-document file://aws/iam_policies/lambda_trust_policy.json \
    --description "Role for WeatherPulse Lambda ETL function"

# Attach the S3 + CloudWatch permissions policy
aws iam put-role-policy \
    --role-name weatherpulse-lambda-role \
    --policy-name weatherpulse-lambda-s3-policy \
    --policy-document file://aws/iam_policies/lambda_s3_policy.json

# Note the Role ARN from the output — you'll need it next
# It looks like: arn:aws:iam::123456789012:role/weatherpulse-lambda-role
```

### Step 2.2: Package the Lambda Function

The Lambda function needs all Python dependencies bundled into a .zip file.

**On Linux/Mac/WSL:**
```bash
cd aws
chmod +x package_lambda.sh
./package_lambda.sh
```

**On Windows (PowerShell):**
```powershell
# Create a build directory
$buildDir = "aws\lambda_build"
if (Test-Path $buildDir) { Remove-Item $buildDir -Recurse -Force }
New-Item -ItemType Directory -Path $buildDir

# Install dependencies into it
pip install -r aws\lambda_requirements.txt -t $buildDir --only-binary=:all:

# Copy the Lambda function
Copy-Item aws\lambda_etl.py $buildDir\

# Zip it (requires 7-Zip or PowerShell 5+)
Compress-Archive -Path "$buildDir\*" -DestinationPath "aws\lambda_package.zip" -Force

# Clean up
Remove-Item $buildDir -Recurse -Force

Write-Host "✅ Created aws\lambda_package.zip"
```

### Step 2.3: Create the Lambda Function

```bash
aws lambda create-function \
    --function-name weatherpulse-etl \
    --runtime python3.11 \
    --role arn:aws:iam::YOUR_ACCOUNT_ID:role/weatherpulse-lambda-role \
    --handler lambda_etl.lambda_handler \
    --zip-file fileb://aws/lambda_package.zip \
    --timeout 120 \
    --memory-size 512 \
    --environment "Variables={S3_BUCKET_NAME=weatherpulse-data-yourname,AWS_REGION=ap-south-1}" \
    --region ap-south-1
```

> [!NOTE]
> - `--handler lambda_etl.lambda_handler` tells Lambda: "In the file `lambda_etl.py`, call the function `lambda_handler`"
> - `--timeout 120` gives it 2 minutes to run (ETL takes ~30 seconds)
> - `--memory-size 512` gives it 512 MB RAM (Pandas needs memory for DataFrames)

### Step 2.4: Test the Lambda Function

```bash
# Invoke manually (synchronous test)
aws lambda invoke \
    --function-name weatherpulse-etl \
    --region ap-south-1 \
    --log-type Tail \
    --payload '{}' \
    output.json

# Check the result
type output.json
```

Expected output:
```json
{
  "statusCode": 200,
  "body": "{\"status\": \"success\", \"cities_processed\": 5, \"total_records\": 1830, ...}"
}
```

### Step 2.5: (Optional) Schedule with EventBridge

> 🧠 **EventBridge** is like a cron job in the cloud. You set a schedule, and AWS automatically triggers your Lambda at that time.

```bash
# Create a rule that runs every day at 00:30 UTC (6:00 AM IST)
aws events put-rule \
    --name weatherpulse-daily-etl \
    --schedule-expression "cron(30 0 * * ? *)" \
    --description "Run WeatherPulse ETL daily at 6 AM IST" \
    --region ap-south-1

# Give EventBridge permission to invoke the Lambda
aws lambda add-permission \
    --function-name weatherpulse-etl \
    --statement-id eventbridge-daily \
    --action lambda:InvokeFunction \
    --principal events.amazonaws.com \
    --source-arn arn:aws:events:ap-south-1:YOUR_ACCOUNT_ID:rule/weatherpulse-daily-etl \
    --region ap-south-1

# Connect the rule to the Lambda
aws events put-targets \
    --rule weatherpulse-daily-etl \
    --targets "Id"="1","Arn"="arn:aws:lambda:ap-south-1:YOUR_ACCOUNT_ID:function:weatherpulse-etl" \
    --region ap-south-1
```

✅ **Checkpoint:** Invoke the Lambda from the AWS Console → Lambda → weatherpulse-etl → Test. Check CloudWatch Logs for output.

---

## Step 3: Deploy Node.js API on EC2

> 🧠 **What is EC2?**
> EC2 (Elastic Compute Cloud) is a virtual computer in AWS's data center. You pick the size (t2.micro = 1 vCPU, 1 GB RAM — plenty for our API), launch it, and SSH in like a remote desktop. The t2.micro is **free for 12 months**.

### Step 3.1: Launch an EC2 Instance

1. Go to [EC2 Console](https://console.aws.amazon.com/ec2/home) → **Launch Instance**

2. Configure:

   | Setting | Value |
   |---|---|
   | **Name** | `weatherpulse-api` |
   | **AMI** | Amazon Linux 2023 (free tier eligible) |
   | **Instance type** | `t2.micro` (Free Tier) |
   | **Key pair** | Create new → name: `weatherpulse-key` → Download `.pem` file |
   | **Network settings** | Click **Edit** → see below |

3. **Security Group** (firewall rules):
   - Click **Create security group**
   - Name: `weatherpulse-api-sg`
   - Add rules:

   | Type | Port | Source | Purpose |
   |---|---|---|---|
   | SSH | 22 | My IP | Your SSH access |
   | Custom TCP | 3000 | 0.0.0.0/0 | API access from anywhere |

4. **Storage:** 8 GB (default, free tier)

5. **Advanced details → IAM instance profile:**
   - Create a new role with `AmazonS3ReadOnlyAccess` policy
   - Or use the `ec2_s3_readonly_policy.json` from `aws/iam_policies/`

6. Click **Launch Instance**

> [!IMPORTANT]
> Save your `.pem` key file somewhere safe (e.g., `C:\Users\racha\.ssh\weatherpulse-key.pem`). You need it to SSH into the instance. If you lose it, you can't access the server.

### Step 3.2: Connect to Your EC2 Instance

```bash
# Find your instance's Public IP in the EC2 Console

# On Windows (PowerShell) — make the key file read-only first:
icacls "C:\Users\racha\.ssh\weatherpulse-key.pem" /inheritance:r /grant:r "%USERNAME%:R"

# SSH in:
ssh -i "C:\Users\racha\.ssh\weatherpulse-key.pem" ec2-user@YOUR_EC2_PUBLIC_IP
```

### Step 3.3: Set Up the Server

**Option A: Run the Setup Script (Recommended)**

Upload the setup script and run it:
```bash
# From your LOCAL machine — upload the script
scp -i weatherpulse-key.pem aws/ec2_setup.sh ec2-user@YOUR_EC2_IP:~/

# On the EC2 instance
chmod +x ~/ec2_setup.sh
./ec2_setup.sh
```

Then upload your API source files:
```bash
# From your LOCAL machine — upload api/ source files
scp -i weatherpulse-key.pem -r api/server.js api/db.js api/routes/ ec2-user@YOUR_EC2_IP:~/weather-dashboard/api/
```

**Option B: Manual Setup**

```bash
# 1. Update packages
sudo yum update -y

# 2. Install Node.js
sudo dnf install -y nodejs npm

# 3. Install PM2 (process manager)
sudo npm install -g pm2

# 4. Create project directory
mkdir -p ~/weather-dashboard/api/routes ~/weather-dashboard/data

# 5. Download database from S3
aws s3 cp s3://weatherpulse-data-yourname/db/weather.db ~/weather-dashboard/data/weather.db

# 6. Upload your API files from local machine (run on LOCAL, not EC2):
#    scp -i weatherpulse-key.pem -r api/* ec2-user@YOUR_IP:~/weather-dashboard/api/

# 7. Install npm dependencies
cd ~/weather-dashboard/api
npm install --production

# 8. Create .env
echo "PORT=3000" > .env
echo "DB_ENGINE=sqlite" >> .env

# 9. Start with PM2
pm2 start server.js --name weatherpulse-api
pm2 save
sudo env PATH=$PATH:/usr/bin pm2 startup systemd -u ec2-user --hp /home/ec2-user
```

### Step 3.4: Verify the Live API

```bash
# From your local machine or browser:
curl http://YOUR_EC2_PUBLIC_IP:3000/api/health

# Test all endpoints:
curl http://YOUR_EC2_PUBLIC_IP:3000/api/cities
curl http://YOUR_EC2_PUBLIC_IP:3000/api/summary
curl "http://YOUR_EC2_PUBLIC_IP:3000/api/trends?city=Mumbai"
curl "http://YOUR_EC2_PUBLIC_IP:3000/api/compare?cities=Mumbai,Delhi"
```

✅ **Checkpoint:** All 4 API endpoints return JSON data from your cloud-hosted instance.

---

## Step 4: Monitor with CloudWatch

> 🧠 **CloudWatch** is AWS's built-in monitoring service. Every Lambda invocation automatically logs output there. For EC2, you can install the CloudWatch agent.

### View Lambda Logs

1. Go to [CloudWatch Console](https://console.aws.amazon.com/cloudwatch/home)
2. Click **Logs** → **Log groups**
3. Find `/aws/lambda/weatherpulse-etl`
4. Click the latest log stream to see your ETL output

### View Lambda Logs via CLI

```bash
# Get the latest log events
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/weatherpulse-etl

# Tail logs in real-time (requires aws-cli v2)
aws logs tail /aws/lambda/weatherpulse-etl --follow --region ap-south-1
```

---

## Step 5: Connect Power BI to Live API (Optional)

Now that your API is live on EC2, you can connect Power BI to it instead of local CSV files:

1. Open `powerbi/weather_dashboard.pbix`
2. **Home** → **Get Data** → **Web**
3. Enter: `http://YOUR_EC2_PUBLIC_IP:3000/api/summary`
4. Power BI will parse the JSON and you can shape it in Power Query
5. Set up a **Scheduled Refresh** to keep data fresh

> [!NOTE]
> For this to work, your EC2 instance must be running and the security group must allow traffic from Power BI's IP ranges (or use `0.0.0.0/0` for port 3000).

---

## 📂 Final AWS Folder Structure

```
aws/
├── lambda_etl.py              ← Lambda function (serverless ETL)
├── lambda_requirements.txt    ← Python deps for Lambda
├── package_lambda.sh          ← Script to build Lambda .zip package
├── s3_upload.py               ← Upload local data to S3
├── ec2_setup.sh               ← Automated EC2 instance provisioning
├── ec2_security_group.json    ← Security group reference config
├── deploy_notes.md            ← THIS FILE (you are here!)
├── iam_policies/
│   ├── lambda_s3_policy.json      ← Lambda permissions (S3 + CloudWatch)
│   ├── lambda_trust_policy.json   ← Lambda trust relationship
│   └── ec2_s3_readonly_policy.json ← EC2 read-only S3 access
└── lambda_package.zip         ← (generated) Deployment package
```

---

## 🔐 Security Best Practices

| Practice | Why |
|---|---|
| Never commit AWS keys to Git | Leaked keys = someone mines crypto on your account |
| Use IAM roles for EC2/Lambda, not access keys | Roles auto-rotate; keys don't |
| Restrict SSH to your IP only | Prevents brute-force attacks |
| Use `.env` for secrets, not hardcoded values | Easy rotation, not in source code |
| Enable MFA on your AWS root account | Prevents account takeover |

---

## 💰 Cost Tracking

To make sure you stay within Free Tier:

1. Go to [AWS Billing Dashboard](https://console.aws.amazon.com/billing/home)
2. Click **Free Tier** in the left menu
3. Check usage vs limits for S3, Lambda, EC2
4. Set up a **Billing Alert**: Billing → Budgets → Create a budget → \$1 threshold

> [!WARNING]
> **When you're done experimenting**, stop or terminate your EC2 instance to avoid charges after the Free Tier period ends:
> ```bash
> # Stop (preserves data, no compute charges):
> aws ec2 stop-instances --instance-ids i-YOUR_INSTANCE_ID --region ap-south-1
>
> # Or terminate (deletes everything):
> aws ec2 terminate-instances --instance-ids i-YOUR_INSTANCE_ID --region ap-south-1
> ```

---

## ✅ Phase 4 Verification Checklist

| Test | Expected Result |
|---|---|
| `aws s3 ls s3://weatherpulse-data-yourname/ --recursive` | 7 files listed |
| Lambda test invocation | `statusCode: 200`, 1830 records processed |
| CloudWatch logs show ETL output | Extract → Transform → Load logged |
| `curl http://EC2_IP:3000/api/health` | `{"status": "healthy", ...}` |
| `curl http://EC2_IP:3000/api/summary` | Full JSON summary with 5 cities |
| Power BI connects to live API | Dashboard renders with live data |

---

## 🎤 Interview Story (Complete Project)

> *"I built a City Weather Intelligence Dashboard that ingests real historical weather data from the Open-Meteo API for 5 Indian cities. I wrote a **Python ETL pipeline** using **Pandas** for data cleaning and feature engineering — things like heatwave flags, rolling averages, and seasonal categorisation — and **NumPy** for statistical computations. The cleaned data is stored in both **PostgreSQL** and **SQLite** databases.*
>
> *I exposed the processed data through a **Node.js Express REST API** with four endpoints. For visualisation, I built a three-page **Power BI** dashboard with **DAX** measures, slicers, and drill-through navigation.*
>
> *Finally, I deployed the whole system on **AWS**: raw and cleaned data stored in **S3**, the ETL automated via a **Lambda** function scheduled with **EventBridge**, and the live API hosted on an **EC2 t2.micro** instance managed by **PM2**. I configured **IAM** roles with least-privilege policies and set up **CloudWatch** monitoring for the Lambda function."*
