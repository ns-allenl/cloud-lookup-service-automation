#!/usr/bin/env python3
"""
Delete TestRail test run script
Usage: python delete_test_run.py <run_id>
       python delete_test_run.py --list [--project-id PROJECT_ID]
       python delete_test_run.py --interactive
"""
import sys
import os
import argparse
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from testrail_integration import TestRailAPIClient, ConfigManager
import configparser

def get_testrail_client():
    """Initialize TestRail API client from config"""
    try:
        # Read config file
        config_path = os.path.join(os.path.dirname(__file__), '..', '..', 'robin.cfg')
        config = configparser.ConfigParser()
        config.read(config_path)
        
        # Get credentials
        url = config.get('API', 'url')
        username = config.get('API', 'username') 
        password = config.get('API', 'password')
        
        print(f"Connecting to TestRail: {url}")
        return TestRailAPIClient(url, username, password)
        
    except Exception as e:
        print(f"Failed to initialize TestRail client: {e}")
        return None

def list_test_runs(client, project_id=None):
    """List recent test runs"""
    try:
        if not project_id:
            # Get default project ID from config
            config_path = os.path.join(os.path.dirname(__file__), '..', '..', 'robin.cfg')
            config = configparser.ConfigParser()
            config.read(config_path)
            project_id = int(config.get('TESTRUN', 'project_id', fallback='18'))
        
        print(f"\n=== Recent Test Runs (Project {project_id}) ===")
        
        # Get runs for the project
        response = client.session.get(f"{client.base_url}get_runs/{project_id}")
        response.raise_for_status()
        data = response.json()
        
        # Handle different response formats
        if isinstance(data, dict):
            runs = data.get('runs', []) if 'runs' in data else []
        elif isinstance(data, list):
            runs = data
        else:
            runs = []
        
        if not runs:
            print("No test runs found.")
            return []
        
        # Sort by created date (newest first)
        runs.sort(key=lambda x: x.get('created_on', 0), reverse=True)
        
        # Show last 20 runs
        recent_runs = runs[:20]
        
        print(f"{'ID':<10} {'Name':<40} {'Status':<15} {'Created':<20}")
        print("-" * 85)
        
        for run in recent_runs:
            run_id = run['id']
            name = run['name'][:37] + "..." if len(run['name']) > 40 else run['name']
            
            # Status mapping
            is_completed = run.get('is_completed')
            if is_completed is None:
                status = "Active"
            elif is_completed == 0:
                status = "Active"
            elif is_completed == 1:
                status = "Closed"
            else:
                status = "Unknown"
            
            # Format creation date
            created_on = run.get('created_on')
            if created_on:
                created_date = datetime.fromtimestamp(created_on).strftime('%Y-%m-%d %H:%M')
            else:
                created_date = "Unknown"
            
            print(f"{run_id:<10} {name:<40} {status:<15} {created_date:<20}")
        
        return recent_runs
        
    except Exception as e:
        print(f"Error listing test runs: {e}")
        return []

def get_test_run_details(client, run_id):
    """Get detailed information about a test run"""
    try:
        response = client.session.get(f"{client.base_url}get_run/{run_id}")
        response.raise_for_status()
        run = response.json()
        
        print(f"\n=== Test Run Details ===")
        print(f"ID: {run['id']}")
        print(f"Name: {run['name']}")
        print(f"Description: {run.get('description', 'None')}")
        print(f"Project ID: {run['project_id']}")
        print(f"Suite ID: {run['suite_id']}")
        
        # Status
        status_map = {
            1: "Active",
            2: "Closed", 
            3: "Archived"
        }
        status = status_map.get(run.get('is_completed', 1), "Unknown")
        print(f"Status: {status}")
        
        # Dates
        created_on = run.get('created_on')
        if created_on:
            created_date = datetime.fromtimestamp(created_on).strftime('%Y-%m-%d %H:%M:%S')
            print(f"Created: {created_date}")
        
        completed_on = run.get('completed_on')
        if completed_on:
            completed_date = datetime.fromtimestamp(completed_on).strftime('%Y-%m-%d %H:%M:%S')
            print(f"Completed: {completed_date}")
        
        # Test counts
        print(f"Test Count: {run.get('test_count', 0)}")
        print(f"Passed: {run.get('passed_count', 0)}")
        print(f"Failed: {run.get('failed_count', 0)}")
        print(f"Blocked: {run.get('blocked_count', 0)}")
        print(f"Untested: {run.get('untested_count', 0)}")
        print(f"Retest: {run.get('retest_count', 0)}")
        
        return run
        
    except Exception as e:
        print(f"Error getting test run details: {e}")
        return None

def delete_test_run(client, run_id, force=False):
    """Delete a test run"""
    try:
        # First get run details
        run = get_test_run_details(client, run_id)
        if not run:
            return False
        
        # Confirm deletion unless force flag is set
        if not force:
            print(f"\n Are you sure you want to delete test run {run_id} '{run['name']}'?")
            print("This action cannot be undone!")
            
            while True:
                confirm = input("Type 'DELETE' to confirm, or 'n' to cancel: ").strip()
                if confirm == 'DELETE':
                    break
                elif confirm.lower() in ['n', 'no', 'cancel']:
                    print("Deletion cancelled.")
                    return False
                else:
                    print("Please type 'DELETE' to confirm or 'n' to cancel.")
        
        # Attempt to delete
        print(f"\nDeleting test run {run_id}...")
        response = client.session.post(f"{client.base_url}delete_run/{run_id}")
        
        if response.status_code == 200:
            print(f"SUCCESSfully deleted test run {run_id}")
            return True
        elif response.status_code == 403:
            print(f" Permission denied: You don't have permission to delete test run {run_id}")
            print("Note: Only users with admin privileges can delete test runs")
            return False
        else:
            response.raise_for_status()
            
    except Exception as e:
        print(f" Error deleting test run {run_id}: {e}")
        return False

def interactive_mode(client):
    """Interactive mode for deleting test runs"""
    print("\n=== Interactive Test Run Deletion ===")
    
    # List recent runs
    runs = list_test_runs(client)
    if not runs:
        return
    
    while True:
        print(f"\nCommands:")
        print("  <run_id>  - Delete a specific test run")
        print("  list      - Refresh the list")
        print("  quit      - Exit")
        
        choice = input("\nEnter command: ").strip()
        
        if choice.lower() in ['quit', 'exit', 'q']:
            break
        elif choice.lower() == 'list':
            runs = list_test_runs(client)
        elif choice.isdigit():
            run_id = int(choice)
            delete_test_run(client, run_id)
        else:
            print("Invalid command. Please enter a run ID, 'list', or 'quit'.")

def main():
    parser = argparse.ArgumentParser(description='Delete TestRail test runs')
    parser.add_argument('run_id', nargs='?', type=int, help='Test run ID to delete')
    parser.add_argument('--list', action='store_true', help='List recent test runs')
    parser.add_argument('--project-id', type=int, help='Project ID for listing runs')
    parser.add_argument('--interactive', '-i', action='store_true', help='Interactive mode')
    parser.add_argument('--force', '-f', action='store_true', help='Force deletion without confirmation')
    
    args = parser.parse_args()
    
    # Initialize TestRail client
    client = get_testrail_client()
    if not client:
        sys.exit(1)
    
    try:
        if args.interactive:
            interactive_mode(client)
        elif args.list:
            list_test_runs(client, args.project_id)
        elif args.run_id:
            delete_test_run(client, args.run_id, args.force)
        else:
            # No arguments provided, show help
            parser.print_help()
            print("\nExample usage:")
            print("  python delete_test_run.py --list")
            print("  python delete_test_run.py 75182")
            print("  python delete_test_run.py --interactive")
            
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
