#!/bin/bash

# CloudLookup Automation Testing Framework - Quick Start

echo "🚀 CloudLookup Automation Testing Framework"
echo "==========================================="
echo ""

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo " Python 3 is required but not installed."
    exit 1
fi

echo " Python version: $(python3 --version)"

# install librarys
echo ""
echo "📦 Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "🧪 Available test commands:"
echo ""
echo "1. Run basic tests:"
echo "   python run_automation.py --pytest"
echo ""
echo "2. Run tests with TestRail integration:"
echo "   python run_automation.py --pytest --robin"
echo ""
echo "3. Run specific test:"
echo "   python run_automation.py --pytest --robin --test-function test_framework_integration"
echo ""

# Check config
if [ -f "robin.cfg" ]; then
    echo " TestRail configuration file found: robin.cfg"
else
    echo " TestRail configuration file not found."
    echo "   Create robin.cfg for TestRail integration."
    echo "   See TESTRAIL_SETUP.md for details."
fi

echo ""
echo "📚 Documentation:"
echo "   README.md - Main documentation"
echo "   TESTRAIL_SETUP.md - TestRail setup guide"
echo ""
echo "🎯 Quick test:"
echo "   python run_automation.py --pytest --robin --test-function test_framework_integration"
echo ""
echo "Happy testing! 🚀"
