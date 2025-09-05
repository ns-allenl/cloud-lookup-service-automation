import pytest
import os
import sys
from pathlib import Path

# Add parent directory to path to import core modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.test_framework import AutomationFramework, DataManager

# Import TestRail integration
try:
    from testrail_integration import pyrobin
    TESTRAIL_AVAILABLE = True
except ImportError:
    TESTRAIL_AVAILABLE = False
    class MockPyRobin:
        @staticmethod
        def case(*args, **kwargs):
            def decorator(func):
                return func
            return decorator
    pyrobin = MockPyRobin()

class TestDataUploadAutomation:
    @pytest.fixture(scope="class")
    def automation(self):
        """Setup test automation instance"""
        # Get the project root by going up from tests directory
        project_root = Path(__file__).parent.parent.parent
        return AutomationFramework(str(project_root))
    
    @pytest.fixture(scope="class")
    def manager(self):
        """Setup test data manager instance"""
        # Get the project root by going up from tests directory
        project_root = Path(__file__).parent.parent.parent
        return DataManager(str(project_root))

    @pyrobin.case('C2457573', name="Database Connectivity Test")
    def test_database_connections(self, manager):
        """
        Test database connectivity - should run first
        
        This test verifies that all required database connections (PostgreSQL, MySQL, Redshift) 
        are working properly.
        
        steps:
        1. Connect to PostgreSQL database and query n_nrds_v4 table
        2. Connect to MySQL database and query inline_db table  
        3. Connect to Redshift database and query urlc.urlc_release table
        4. Verify all connections return valid record counts
        
        expected:
        All database connections should be successful and return record counts >= 0
        """
        # Test PostgreSQL - check if connection is supported
        try:
            postgres_count = manager.get_db_record_count('n_nrds_v4', 'postgres')
            print(f"PostgreSQL connection successful, record count: {postgres_count}")
            assert postgres_count >= 0, "PostgreSQL connection failed or returned invalid count"
        except Exception as e:
            pytest.fail(f"PostgreSQL connection test failed: {e}")
        
        # Test MySQL  
        try:
            mysql_count = manager.get_db_record_count('inline_db', 'mysql')
            print(f"MySQL connection successful, record count: {mysql_count}")
            assert mysql_count >= 0, "MySQL connection failed or returned invalid count"
        except Exception as e:
            pytest.fail(f"MySQL connection test failed: {e}")
        
        # Test Redshift
        try:
            redshift_count = manager.get_db_record_count('urlc.urlc_release', 'redshift')
            print(f"Redshift connection successful, record count: {redshift_count}")
            assert redshift_count >= 0, "Redshift connection failed or returned invalid count"
        except Exception as e:
            pytest.fail(f"Redshift connection test failed: {e}")

    @pyrobin.case('C2457580', name="Framework Integration Test")
    def test_framework_integration(self, automation):
        """
        Test framework integration - verify automation object works correctly
        
        This test verifies that the AutomationFramework is properly initialized 
        and all core functionality is working.
        
        steps:
        1. Verify AutomationFramework object is properly initialized
        2. Check that DataManager is available and working
        3. Verify test case discovery is working
        4. Test report generation functionality
        
        expected:
        All framework components should be properly initialized and functional
        """
        # Test automation object is properly initialized
        assert automation.manager is not None, "DataManager not initialized"
        assert automation.available_test_cases is not None, "Test cases not discovered"
        
        # Test list test cases
        test_cases = automation.list_test_cases()
        assert len(test_cases) > 0, "No test cases found"
        
        # Run a simple test case to generate test results
        if test_cases:
            first_case = test_cases[0]  # test_cases is a list, not a dict
            print(f"Running test case '{first_case}' to generate test results...")
            result = automation.run_specific_test_case(first_case, submit_batch_job=False)
            assert result is not None, "Test case execution failed"
        
        # Test generate a report
        report = automation.generate_report()
        assert "Test Automation Report" in report or "CloudLookup Test Execution Summary" in report, "Report generation failed"
        
        print(f"Framework integration test passed. Found {len(test_cases)} test cases.")

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
