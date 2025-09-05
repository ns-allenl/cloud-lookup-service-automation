#!/usr/bin/env python3
"""
Test script to check TestRail status IDs
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'automation_framework'))

from testrail_integration import TestRailAPIClient
import configparser

def test_testrail_status():
    """Test TestRail status IDs by querying the API"""
    
    # Read config
    config = configparser.ConfigParser()
    config.read('robin.cfg')
    
    # Get credentials
    url = config.get('API', 'url')
    username = config.get('API', 'username') 
    password = config.get('API', 'password')
    project_id = int(config.get('TESTRUN', 'project_id'))
    
    print(f"Connecting to TestRail: {url}")
    
    try:
        # Create API client
        client = TestRailAPIClient(url, username, password)
        
        # Get case statuses
        response = client.session.get(f"{client.base_url}get_statuses")
        response.raise_for_status()
        statuses = response.json()
        
        print("\n=== TestRail Status IDs ===")
        for status in statuses:
            print(f"ID: {status['id']} - Name: {status['name']} - Label: {status['label']}")
            
        return statuses
        
    except Exception as e:
        print(f"Error: {e}")
        return None

if __name__ == "__main__":
    test_testrail_status()
