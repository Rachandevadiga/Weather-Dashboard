"""
WeatherPulse - AWS S3 Upload Script
Uploads raw JSON files, cleaned CSV, and SQLite database to an S3 bucket.

🧠 What this does:
    Amazon S3 (Simple Storage Service) is like a cloud-based file system.
    You create a "bucket" (think: a named folder in the cloud) and upload files
    into it. Every file gets a URL you can access from anywhere.

    This script:
    1. Creates the S3 bucket if it doesn't exist
    2. Uploads data/raw/*.json        → s3://bucket/raw/
    3. Uploads data/cleaned/*.csv     → s3://bucket/cleaned/
    4. Uploads data/weather.db        → s3://bucket/db/

Usage:
    # Set environment variables first (or use AWS CLI `aws configure`)
    set AWS_REGION=ap-south-1
    set S3_BUCKET_NAME=weatherpulse-data-<your-unique-suffix>

    python aws/s3_upload.py
"""

import logging
import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# S3 bucket name MUST be globally unique across all AWS accounts.
# Replace <your-unique-suffix> with something like your name or a random string.
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "weatherpulse-data-demo")


# ---------------------------------------------------------------------------
# S3 Helper Functions
# ---------------------------------------------------------------------------

def get_s3_client():
    """
    Creates and returns a boto3 S3 client.

    🧠 boto3 is the official AWS SDK for Python.
    It reads credentials from:
      1. Environment variables (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)
      2. ~/.aws/credentials file (created by `aws configure`)
      3. IAM role (if running on EC2 or Lambda — automatic, no keys needed)
    """
    return boto3.client("s3", region_name=AWS_REGION)


def create_bucket_if_not_exists(s3_client, bucket_name: str) -> bool:
    """
    Creates an S3 bucket if it doesn't already exist.

    🧠 S3 bucket names are globally unique across ALL AWS accounts worldwide.
    If someone else already has 'weatherpulse-data', you must pick a different name.
    The LocationConstraint tells AWS which physical data centre to store files in.
    ap-south-1 = Mumbai region (closest to India, lowest latency).
    """
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        logging.info(f"✅ Bucket '{bucket_name}' already exists.")
        return True
    except ClientError as e:
        error_code = int(e.response["Error"]["Code"])
        if error_code == 404:
            logging.info(f"Creating bucket '{bucket_name}' in {AWS_REGION}...")
            try:
                # us-east-1 is special — no LocationConstraint needed
                if AWS_REGION == "us-east-1":
                    s3_client.create_bucket(Bucket=bucket_name)
                else:
                    s3_client.create_bucket(
                        Bucket=bucket_name,
                        CreateBucketConfiguration={
                            "LocationConstraint": AWS_REGION
                        },
                    )
                logging.info(f"✅ Created bucket '{bucket_name}'")
                return True
            except ClientError as create_err:
                logging.error(f"❌ Failed to create bucket: {create_err}")
                return False
        elif error_code == 403:
            logging.error(f"❌ Bucket '{bucket_name}' exists but you don't have access.")
            return False
        else:
            raise


def upload_file(s3_client, local_path: Path, s3_key: str, bucket: str) -> bool:
    """
    Uploads a single file to S3.

    🧠 s3_key is the "path" inside the bucket.
    Example: upload_file(client, Path("data/raw/mumbai_raw.json"), "raw/mumbai_raw.json", "my-bucket")
    This creates: s3://my-bucket/raw/mumbai_raw.json
    """
    try:
        s3_client.upload_file(str(local_path), bucket, s3_key)
        size_kb = local_path.stat().st_size / 1024
        logging.info(f"  ↑ {s3_key} ({size_kb:.1f} KB)")
        return True
    except ClientError as e:
        logging.error(f"  ❌ Failed to upload {local_path.name}: {e}")
        return False


def upload_directory(s3_client, local_dir: Path, s3_prefix: str, bucket: str, pattern: str = "*") -> int:
    """
    Uploads all matching files from a local directory to an S3 prefix.
    Returns the count of files uploaded.
    """
    if not local_dir.exists():
        logging.warning(f"⚠️ Directory not found: {local_dir}")
        return 0

    files = list(local_dir.glob(pattern))
    if not files:
        logging.warning(f"⚠️ No files matching '{pattern}' in {local_dir}")
        return 0

    uploaded = 0
    for file_path in sorted(files):
        if file_path.is_file():
            s3_key = f"{s3_prefix}/{file_path.name}"
            if upload_file(s3_client, file_path, s3_key, bucket):
                uploaded += 1

    return uploaded


# ---------------------------------------------------------------------------
# Main Upload Orchestration
# ---------------------------------------------------------------------------

def run_s3_upload():
    """
    Main function: creates bucket (if needed) and uploads all project data.
    """
    logging.info("=" * 60)
    logging.info("☁️  WeatherPulse S3 Upload")
    logging.info(f"Bucket:  {S3_BUCKET_NAME}")
    logging.info(f"Region:  {AWS_REGION}")
    logging.info("=" * 60)

    s3 = get_s3_client()

    # Step 1: Ensure bucket exists
    if not create_bucket_if_not_exists(s3, S3_BUCKET_NAME):
        logging.error("Cannot proceed without a valid S3 bucket. Exiting.")
        sys.exit(1)

    total_uploaded = 0

    # Step 2: Upload raw JSON files
    logging.info("\n📂 Uploading raw JSON data → s3://raw/")
    raw_dir = DATA_DIR / "raw"
    total_uploaded += upload_directory(s3, raw_dir, "raw", S3_BUCKET_NAME, "*_raw.json")

    # Step 3: Upload cleaned CSV files
    logging.info("\n📂 Uploading cleaned CSV data → s3://cleaned/")
    cleaned_dir = DATA_DIR / "cleaned"
    total_uploaded += upload_directory(s3, cleaned_dir, "cleaned", S3_BUCKET_NAME, "*.csv")

    # Step 4: Upload SQLite database backup
    db_path = DATA_DIR / "weather.db"
    if db_path.exists():
        logging.info("\n📂 Uploading SQLite database → s3://db/")
        if upload_file(s3, db_path, "db/weather.db", S3_BUCKET_NAME):
            total_uploaded += 1

    # Summary
    logging.info("\n" + "=" * 60)
    logging.info(f"🎉 Upload complete! {total_uploaded} files uploaded to s3://{S3_BUCKET_NAME}/")
    logging.info("=" * 60)

    # Print the S3 console URL for quick verification
    console_url = f"https://s3.console.aws.amazon.com/s3/buckets/{S3_BUCKET_NAME}?region={AWS_REGION}"
    logging.info(f"\n🔗 View in AWS Console: {console_url}")

    return total_uploaded


if __name__ == "__main__":
    run_s3_upload()
