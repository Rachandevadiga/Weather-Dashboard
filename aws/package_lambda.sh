#!/bin/bash
# ============================================================
# WeatherPulse — Lambda Deployment Package Builder
# ============================================================
#
# 🧠 What this does:
#   AWS Lambda needs your code AND all its dependencies zipped into
#   a single .zip file (called a "deployment package"). This script:
#     1. Creates a clean temp directory
#     2. Installs Python dependencies into it
#     3. Copies your lambda_etl.py into it
#     4. Zips everything into lambda_package.zip
#
# Usage:
#   cd weather-dashboard/aws
#   chmod +x package_lambda.sh
#   ./package_lambda.sh
#
# Output:
#   aws/lambda_package.zip — Ready to upload to AWS Lambda
#
# Note:
#   For the best compatibility, run this on Amazon Linux or use Docker:
#   docker run -v "$PWD":/var/task -w /var/task public.ecr.aws/lambda/python:3.11 \
#       bash package_lambda.sh
#
# ============================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/lambda_build"
OUTPUT_ZIP="$SCRIPT_DIR/lambda_package.zip"

echo "============================================================"
echo "📦 Packaging WeatherPulse Lambda function"
echo "============================================================"

# Clean previous build
rm -rf "$BUILD_DIR" "$OUTPUT_ZIP"
mkdir -p "$BUILD_DIR"

# Step 1: Install dependencies into the build directory
echo ""
echo ">>> Installing Python dependencies..."
pip install \
    --target "$BUILD_DIR" \
    --platform manylinux2014_x86_64 \
    --implementation cp \
    --python-version 3.11 \
    --only-binary=:all: \
    -r "$SCRIPT_DIR/lambda_requirements.txt" \
    2>/dev/null || \
pip install --target "$BUILD_DIR" -r "$SCRIPT_DIR/lambda_requirements.txt"

# Step 2: Copy the Lambda function
echo ""
echo ">>> Copying lambda_etl.py..."
cp "$SCRIPT_DIR/lambda_etl.py" "$BUILD_DIR/"

# Step 3: Zip it all up
echo ""
echo ">>> Creating deployment package..."
cd "$BUILD_DIR"
zip -r9 "$OUTPUT_ZIP" . -x "*.pyc" "__pycache__/*" "*.dist-info/*" "tests/*"
cd "$SCRIPT_DIR"

# Clean up build directory
rm -rf "$BUILD_DIR"

# Summary
ZIP_SIZE=$(du -sh "$OUTPUT_ZIP" | cut -f1)
echo ""
echo "============================================================"
echo "✅ Lambda package ready!"
echo "   File: $OUTPUT_ZIP"
echo "   Size: $ZIP_SIZE"
echo ""
echo "Next: Upload to AWS Lambda via Console or CLI:"
echo "   aws lambda update-function-code \\"
echo "       --function-name weatherpulse-etl \\"
echo "       --zip-file fileb://lambda_package.zip \\"
echo "       --region ap-south-1"
echo "============================================================"
