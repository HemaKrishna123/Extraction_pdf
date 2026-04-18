#!/bin/bash
# Quick start script for SOC 1 Analyzer

set -e

echo "=========================================="
echo "SOC 1 Report Analyzer - Quick Start"
echo "=========================================="
echo ""

# Check if in correct directory
if [ ! -f "requirements.txt" ]; then
    echo "❌ Error: requirements.txt not found"
    echo "Please run this script from the SOC project directory"
    exit 1
fi

# Activate virtual environment
echo "📦 Activating virtual environment..."
if [ ! -d "venv" ]; then
    echo "   Creating venv..."
    python3 -m venv venv
fi
source venv/bin/activate

# Install/update dependencies
echo "📦 Installing dependencies..."
pip install -q -r requirements.txt

# Check .env file
echo ""
if [ ! -f ".env" ]; then
    echo "⚠️  Warning: .env file not found"
    echo "   Please create .env with:"
    echo "   GENESIS_API_KEY=your_api_key"
    echo "   GENESIS_MODEL=Haiku4.5"
    echo ""
fi

# Create necessary directories
mkdir -p input output data logs

# Check for input files
echo ""
echo "📁 Checking input folder..."
pdf_count=$(find input -name "*.pdf" 2>/dev/null | wc -l)
if [ "$pdf_count" -eq 0 ]; then
    echo "   ⚠️  No PDF files found in input/"
    echo "   Please add SOC 1 PDF reports to the input/ folder"
else
    echo "   ✓ Found $pdf_count PDF file(s)"
fi

echo ""
echo "=========================================="
echo "Ready to process! Run:"
echo ""
echo "  source venv/bin/activate"
echo "  python main.py"
echo ""
echo "=========================================="
