import pytest
import os
import sys
import logging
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
        
        @staticmethod
        def defect(*args, **kwargs):
            def decorator(func):
                return func
            return decorator
    pyrobin = MockPyRobin()


class TestRegressionScenarios:
    
    def _process_test_result(self, case_id: str, result: dict):
        """Process test result and handle timeouts/errors with detailed logging"""
        # Setup logger for this test
        logger = logging.getLogger(__name__)
        
        assert result is not None, "Test result should not be None"
        assert result.get('test_case_id') == case_id, f"Test case ID mismatch"
        assert result.get('scenario') == '1', f"Expected scenario 1, got {result.get('scenario')}"
        assert result.get('delete_success', False), "Delete operation failed"
        
        # Get execution logs for analysis
        execution_logs = result.get('execution_logs', [])
        timeout_detected = any('timed out after' in log for log in execution_logs)
        
        # Log execution logs for report visibility (using logging instead of print)
        logger.info(f"=== Execution Logs for {case_id} ===")
        for log in execution_logs[-15:]:  # Show last 15 logs for better context
            logger.info(f"  {log}")
        logger.info("=" * 60)
        
        # Log summary information
        logger.info(f"=== Test Result Summary for {case_id} ===")
        logger.info(f"  Delete Success: {result.get('delete_success', False)}")
        logger.info(f"  Upload Success: {result.get('upload_success', False)}")
        logger.info(f"  Overall Success: {result.get('overall_success', False)}")
        logger.info(f"  Validation Results: {len(result.get('validation_results', []))} files")
        
        # Log validation details if available
        validation_results = result.get('validation_results', [])
        if validation_results:
            logger.info("  Validation Details:")
            for val in validation_results:
                logger.info(f"    - {val.get('file', 'Unknown')}: File({val.get('file_count', 0)}) vs DB({val.get('exists_count', 0)}) - {'✓' if val.get('match', False) else '✗'}")
        
        logger.info("=" * 60)
        
        # Handle timeout
        if timeout_detected:
            timeout_logs = [log for log in execution_logs if 'timed out after' in log]
            timeout_details = "; ".join(timeout_logs)
            logger.warning(f"Test case timeout detected: {timeout_details}")
            pytest.fail(f"Test case '{case_id}' failed due to script timeout: {timeout_details}")
        
        # Assert upload success with detailed error information
        if not result.get('upload_success', False):
            error_logs = execution_logs[-5:] if execution_logs else ['No logs available']
            logger.error(f"Upload operation failed for {case_id}")
            logger.error(f"Recent error logs: {error_logs}")
            pytest.fail(f"Upload operation failed for {case_id}. Recent logs: {error_logs}")
        
        assert result.get('overall_success', False), f"Test case failed: {result.get('error', 'Unknown error')}"
        
        logger.info(f" Test case {case_id} completed successfully")
    @pytest.fixture(scope="class")
    def automation(self):
        """Setup test automation instance"""
        project_root = Path(__file__).parent.parent.parent
        return AutomationFramework(str(project_root))

    @pyrobin.case('C2451964', name="Test Case 1.2.1 - URLF ReleaseDB n_nrds_v4")
    def test_scenario_1_urlf_n_nrds_v4(self, automation):
        """
        Test Case 1: URLF ReleaseDB - n_nrds_v4 data upload
        
        This test verifies the data upload process for URLF ReleaseDB n_nrds_v4 table.
        It tests the complete upload workflow including delete and upload operations.
        
        steps:
        1. Run specific test case "1.2.1 URLF ReleaseDB - n_nrds_v4"
        2. Execute d.py before upload
        3. Execute c.py to upload data to DDB
        4. Validate data integrity and record counts
        
        expected:
        Test case should complete successfully with all validation checks passing
        """
        case_id = "1.2.1 URLF ReleaseDB - n_nrds_v4"
        available_cases = automation.list_test_cases()
        
        if case_id not in available_cases:
            pytest.skip(f"Test case '{case_id}' not found in available test cases")
        
        # Run test case without batch job submission for faster testing
        result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
        # Verify test execution
        assert result is not None, "Test result should not be None"
        assert result.get('test_case_id') == case_id, f"Test case ID mismatch"
        assert result.get('scenario') == '1', f"Expected scenario 1, got {result.get('scenario')}"
        
        # Verify operations completed successfully
        assert result.get('delete_success', False), "Delete operation failed"
        assert result.get('upload_success', False), "Upload operation failed"
        
        # Verify overall success
        assert result.get('overall_success', False), f"Test case failed: {result.get('error', 'Unknown error')}"
        
        print(f"Test case {case_id} completed successfully")

    @pyrobin.case('C2457510', name="Test Case 1.2.2 - URLF ReleaseDB n_nods_v4")
    def test_scenario_1_urlf_n_nods_v4(self, automation):
        """
        Test Scenario 1: URLF ReleaseDB - n_nods_v4 data upload
        
        This test verifies the data upload process for URLF ReleaseDB n_nods_v4 table.
        
        steps:
        1. Run specific test case "1.2.2 URLF ReleaseDB - n_nods_v4""
        2. Execute d.py before upload
        3. Execute c.py to upload data to DDB
        4. Validate data integrity and record counts
        
        expected:
        Test case should complete successfully with all validation checks passing
        """
        case_id = "1.2.2 URLF ReleaseDB - n_nods_v4"
        available_cases = automation.list_test_cases()
        
        if case_id not in available_cases:
            pytest.skip(f"Test case '{case_id}' not found in available test cases")
        
        result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
        # Use the common result processing method
        self._process_test_result(case_id, result)

    @pyrobin.case('C2457581', name="Test Case 1.2.3 URLF ReleaseDB - normalized_domains_v4")
    def test_scenario_1_normalized_domains_v4(self, automation):
        """
        Test Scenario 1: URLF ReleaseDB - normalized_domains_v4 data upload
        
        This test verifies the data upload process for URLF ReleaseDB normalized_domains_v4 table.
        
        steps:
        1. Run specific test case "1.2.3 URLF ReleaseDB - normalized_domains_v4""
        2. Execute d.py before upload
        3. Execute c.py to upload data to DDB
        4. Validate data integrity and record counts
        
        expected:
        Test case should complete successfully with all validation checks passing
        """
        case_id = "1.2.3 URLF ReleaseDB - normalized_domains_v4"
        available_cases = automation.list_test_cases()
        
        if case_id not in available_cases:
            pytest.skip(f"Test case '{case_id}' not found in available test cases")
        
        result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
        # Use the common result processing method
        self._process_test_result(case_id, result)

    @pyrobin.case('C2457582', name="Test Case 1.2.4 URLF ReleaseDB - normalized_urls_v4")
    def test_scenario_1_normalized_urls_v4(self, automation):
        """
        Test Scenario 1: URLF ReleaseDB - normalized_urls_v4 data upload
        
        This test verifies the data upload process for URLF ReleaseDB normalized_urls_v4 table.
        
        steps:
        1. Run specific test case "1.2.4 URLF ReleaseDB - normalized_urls_v4""
        2. Execute d.py before upload
        3. Execute c.py to upload data to DDB
        4. Validate data integrity and record counts
        
        expected:
        Test case should complete successfully with all validation checks passing
        """
        case_id = "1.2.4 URLF ReleaseDB - normalized_urls_v4"
        available_cases = automation.list_test_cases()
        
        if case_id not in available_cases:
            pytest.skip(f"Test case '{case_id}' not found in available test cases")
        
        result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
        # Use the common result processing method
        self._process_test_result(case_id, result)

    @pyrobin.case('C2457583', name="Test Case 1.2.5 Inhouse URLC DB - Inline")
    def test_scenario_1_inline_db(self, automation):
        """
        Test Scenario 1: URLC Inline DB data upload
        
        This test verifies the data upload process for URLC Inline DB table.
        
        steps:
        1. Run specific test case "1.2.5 Inhouse URLC DB - Inline""
        2. Execute d.py before upload
        3. Execute c.py to upload data to DDB
        4. Validate data integrity and record counts
        
        expected:
        Test case should complete successfully with all validation checks passing
        """
        case_id = "1.2.5 Inhouse URLC DB - Inline"
        available_cases = automation.list_test_cases()
        
        if case_id not in available_cases:
            pytest.skip(f"Test case '{case_id}' not found in available test cases")
        
        result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
        # Use the common result processing method
        self._process_test_result(case_id, result)

    @pyrobin.case('C2457584', name="Test Case 1.2.6 URLC Offline DB")
    def test_scenario_1_offline_db(self, automation):
        """
        Test Scenario 1: URLC Offline DB data upload
        
        This test verifies the data upload process for URLC Offline DB table.
        
        steps:
        1. Run specific test case "1.2.6 Inhouse URLC DB - Offline""
        2. Execute d.py before upload
        3. Execute c.py to upload data to DDB
        4. Validate data integrity and record counts
        
        expected:
        Test case should complete successfully with all validation checks passing
        """
        case_id = "1.2.6 Inhouse URLC DB - Offline"
        available_cases = automation.list_test_cases()
        
        if case_id not in available_cases:
            pytest.skip(f"Test case '{case_id}' not found in available test cases")
        
        result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
        # Use the common result processing method
        self._process_test_result(case_id, result)

    # @pyrobin.case('C2451964', name="Test Scenario 2 - DynamoDB Priority Test")
    # def test_scenario_2_dynamodb_priority(self, automation):
    #     """
    #     Test Scenario 2: DynamoDB Priority Test - DB and Update folder processing
        
    #     This test verifies the DynamoDB priority handling with DB and Update folder structure.
        
    #     steps:
    #     1. Run a test case with DB/DDB and Update folder structure
    #     2. Verify DB data upload completes successfully
    #     3. Verify delete operation on Update folder
    #     4. Verify Update data upload completes successfully
    #     5. Validate final data state
        
    #     expected:
    #     Test case should complete successfully handling both DB and Update operations
    #     """
    #     # Find a test case with scenario 2 structure
    #     available_cases = automation.list_test_cases()
    #     scenario_2_cases = [case for case in available_cases if "DynamoDB" in case]
        
    #     if not scenario_2_cases:
    #         pytest.skip("No DynamoDB test cases found for scenario 2 testing")
        
    #     # Use the first available DynamoDB test case
    #     case_id = scenario_2_cases[0]
    #     result = automation.run_specific_test_case(case_id, submit_batch_job=False)
        
    #     assert result is not None, "Test result should not be None"
    #     assert result.get('test_case_id') == case_id, f"Test case ID mismatch"
    #     assert result.get('scenario') == '2', f"Expected scenario 2, got {result.get('scenario')}"
        
    #     # Verify all operations for scenario 2
    #     assert result.get('db_upload_success', False), "DB upload operation failed"
    #     assert result.get('delete_success', False), "Delete operation failed"
    #     assert result.get('update_upload_success', False), "Update upload operation failed"
    #     assert result.get('overall_success', False), f"Test case failed: {result.get('error', 'Unknown error')}"
        
    #     print(f"Test case {case_id} completed successfully")

    # @pyrobin.case('C2451964', name="Batch Job Integration Test")
    # def test_batch_job_integration(self, automation):
    #     """
    #     Test Batch Job Integration
        
    #     This test verifies that batch job submission works correctly after test completion.
        
    #     steps:
    #     1. Run a simple test case with batch job submission enabled
    #     2. Verify test execution completes successfully
    #     3. Verify batch job submission is attempted
    #     4. Check batch job result status
        
    #     expected:
    #     Test should complete and batch job submission should be attempted
    #     """
    #     available_cases = automation.list_test_cases()
        
    #     if not available_cases:
    #         pytest.skip("No test cases available for batch job testing")
        
    #     # Use a simple test case for batch job testing
    #     simple_cases = [case for case in available_cases if "1.2.1" in case or "1.2.2" in case]
        
    #     if not simple_cases:
    #         case_id = available_cases[0]  # Use first available case
    #     else:
    #         case_id = simple_cases[0]  # Use first simple case
        
    #     # Run with batch job submission enabled
    #     result = automation.run_specific_test_case(case_id, submit_batch_job=True)
        
    #     assert result is not None, "Test result should not be None"
    #     assert result.get('test_case_id') == case_id, f"Test case ID mismatch"
        
    #     # Check batch job section exists
    #     assert 'batch_job' in result, "Batch job result should be present"
        
    #     batch_job_result = result.get('batch_job', {})
    #     # Note: We don't assert batch job success as it may fail due to missing AWS credentials
    #     # in test environment, but we verify the attempt was made
    #     assert isinstance(batch_job_result, dict), "Batch job result should be a dictionary"
        
    #     print(f"Test case {case_id} with batch job integration completed")
    #     print(f"Batch job result: {batch_job_result.get('success', 'Unknown')}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
