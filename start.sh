#!/bin/bash
# Paradise City Mayor Dashboard - Startup Script

cd "$(dirname "$0")"

echo "🏙️  Starting Paradise City Mayor Dashboard..."
echo ""

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate venv
source venv/bin/activate

# Install/update dependencies
echo "📦 Checking dependencies..."
pip install -q -r requirements.txt

# Start the server
echo ""
echo "🚀 Starting server..."
echo "🌐 Open: http://localhost:5000"
echo ""
echo "Press Ctrl+C to stop"
echo ""

python app.py
