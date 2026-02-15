#!/usr/bin/env bash
# Discovery Dashboard — one-click setup and run
set -e

echo ""
echo "  ============================================"
echo "   Discovery Dashboard - Setup and Run"
echo "  ============================================"
echo ""

cd "$(dirname "$0")"

# Find Python
PYTHON=""
for cmd in python3 python py; do
    if command -v "$cmd" &>/dev/null; then
        PYTHON="$cmd"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "  Python is not installed."
    echo ""
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "  Install it with:"
        echo "    1. Go to https://www.python.org/downloads/"
        echo "    2. Download and install Python"
        echo "    OR run: brew install python3"
    else
        echo "  Install it with:"
        echo "    sudo apt install python3 python3-venv   (Ubuntu/Debian)"
        echo "    sudo dnf install python3                (Fedora)"
        echo "    Or download from https://www.python.org/downloads/"
    fi
    echo ""
    echo "  Then run this script again."
    exit 1
fi

echo "  Found Python: $PYTHON"

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "  Setting up for first time use (this takes about 30 seconds)..."
    $PYTHON -m venv .venv
fi

# Install/update requirements
echo "  Checking dependencies..."
.venv/bin/pip install -q -r requirements.txt 2>/dev/null || .venv/bin/pip install -r requirements.txt

# Run the dashboard
echo ""
echo "  Fetching data from all sources (this may take a minute)..."
echo ""
.venv/bin/python dashboard.py

# Open the dashboard in browser
if [ -f "output/dashboard.html" ]; then
    echo ""
    echo "  Opening dashboard in your browser..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open "output/dashboard.html"
    elif command -v xdg-open &>/dev/null; then
        xdg-open "output/dashboard.html"
    else
        echo "  Open output/dashboard.html in your browser."
    fi
else
    echo ""
    echo "  Something went wrong — no dashboard was generated."
    echo "  Check the error messages above."
fi

echo ""
echo "  Done! To refresh data, just run this script again."
echo ""
