#!/bin/bash

# CloudLookup Service Container Test Runner
# Usage: ./run_container_tests.sh [OPTIONS]

cd "$(dirname "$0")/../docker"

# Function to check if container exists and is running
check_container() {
    if docker ps --format "table {{.Names}}" | grep -q "cloudlookup-test-automation"; then
        return 0  # Container exists and is running
    else
        return 1  # Container doesn't exist or not running
    fi
}

# Function to start container if needed
ensure_container_running() {
    if ! check_container; then
        echo "Container 'cloudlookup-test-automation' not found or not running."
        echo "Starting container..."
        docker-compose up -d
        sleep 3  # Wait for container to start
        
        if ! check_container; then
            echo "Error: Failed to start container"
            exit 1
        fi
        echo "Container started successfully."
    else
        echo "Using existing container 'cloudlookup-test-automation'"
    fi
}

if [ $# -eq 0 ]; then
    echo "CloudLookup Service Container Test Runner"
    echo "Usage: $0 [command] [options]"
    echo ""
    echo "Commands:"
    echo "  --list                    List all available test cases"
    echo "  --all                     Run all tests (pytest + business tests)"
    echo "  --case <case_name>        Run specific business test case"
    echo "  --pytest                  Run pytest framework tests"
    echo "  --pytest-all              Run all pytest tests (basic + regression)"
    echo ""
    echo "TestRail Integration:"
    echo "  Add '--robin' to any pytest command to enable TestRail integration"
    echo "  Example: $0 --pytest --robin"
    echo ""
    echo "Coverage Reports:"
    echo "  Add '--coverage' to generate coverage reports"
    echo "  Example: $0 --pytest --coverage"
    echo ""
    echo "Specific Test Functions:"
    echo "  Use '--test-function <function_name>' to run specific tests"
    echo "  Example: $0 --pytest --test-function test_database_connections"
    echo ""
    echo "Examples:"
    echo "  $0 --list"
    echo "  $0 --all"
    echo "  $0 --case '1.2.1*'"
    echo "  $0 --pytest"
    echo "  $0 --pytest --robin"
    echo "  $0 --pytest-all --robin"
    echo "  $0 --pytest --coverage"
    echo "  $0 --pytest --test-function test_database_connections"
    echo ""
    echo "Note: Commands support both with and without '--' prefix for compatibility"
    exit 0
fi

COMMAND="$1"
shift

# Remove -- prefix if present for internal processing
if [[ "$COMMAND" == --* ]]; then
    COMMAND="${COMMAND#--}"
fi

# Ensure container is running before executing any command
ensure_container_running

case "$COMMAND" in
    "list")
        echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --list"
        docker exec cloudlookup-test-automation ./run_automation.py --list
        ;;
    "all")
        echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --all"
        docker exec cloudlookup-test-automation ./run_automation.py --all
        ;;
    "case")
        if [ -z "$1" ]; then
            echo "Error: Please specify a test case name"
            echo "Usage: $0 --case <case_name>"
            exit 1
        fi
        echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --case '$1'"
        docker exec cloudlookup-test-automation ./run_automation.py --case "$1"
        ;;
    "pytest")
        if [ "$1" = "--robin" ]; then
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest --robin"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest --robin
        elif [ "$1" = "--coverage" ]; then
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest --coverage"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest --coverage
        elif [ "$1" = "--test-function" ] && [ -n "$2" ]; then
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest --test-function '$2'"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest --test-function "$2"
        else
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest
        fi
        ;;
    "pytest-all")
        if [ "$1" = "--robin" ]; then
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest-all --robin"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest-all --robin
        elif [ "$1" = "--coverage" ]; then
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest-all --coverage"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest-all --coverage
        else
            echo "Running: docker exec cloudlookup-test-automation ./run_automation.py --pytest-all"
            docker exec cloudlookup-test-automation ./run_automation.py --pytest-all
        fi
        ;;
    *)
        echo "Unknown command: $COMMAND"
        echo "Use '$0' without arguments to see available commands"
        echo ""
        echo "Note: Commands support both with and without '--' prefix"
        echo "Examples: $0 --list or $0 list"
        exit 1
        ;;
esac
