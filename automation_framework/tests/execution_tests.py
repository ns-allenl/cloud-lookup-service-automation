"""
CloudLookup Execution Tests - Business test execution layer
Handles CloudLookup business test execution using the core framework
"""
import os
import time
import logging
from pathlib import Path
from typing import Dict, List
from ..core.test_framework import TestFramework
from ..core.test_executor import TestCaseExecutor


class CloudLookupExecutionTests:
    """Execution layer for CloudLookup business tests"""
    
    def __init__(self, project_root: str = None):
        self.framework = TestFramework(project_root)
        self.executor = TestCaseExecutor(
            self.framework.data_manager, 
            self.framework.batch_config
        )
        self.test_results = []
        self.logger = logging.getLogger(__name__)
        
    def run_specific_test_case(self, case_id: str, submit_batch_job: bool = True) -> Dict:
        """Execute a specific test case"""
        self.logger.info(f"Running test case: {case_id}")
        
        # Validate test case exists
        if not self.framework.validate_test_case_exists(case_id):
            return {
                'test_case_id': case_id,
                'overall_success': False,
                'error': f"Test case '{case_id}' not found. Available cases: {self.framework.list_test_cases()}"
            }
        
        # Get test directory and analyze scenario
        test_dir = self.framework.get_test_case_path(case_id)
        
        # Validate test case can be executed
        if not self.executor.validate_test_case(case_id, test_dir):
            return {
                'test_case_id': case_id,
                'overall_success': False,
                'error': 'Test case validation failed'
            }
        
        # Clear execution logs
        self.framework.data_manager.clear_execution_logs()
        
        # Determine and execute scenario
        scenario = self.framework.data_manager.analyze_test_directory(test_dir)
        
        if scenario["type"] == "simple":
            result = self.executor.execute_scenario_1(test_dir)
        elif scenario["type"] == "db_update":
            result = self.executor.execute_scenario_2(test_dir)
        else:
            result = self._handle_custom_scenario(test_dir, scenario)
        
        # Add test case ID and directory info
        result['test_case_id'] = case_id
        result['test_directory'] = str(test_dir)
        
        # Submit batch job if required
        if submit_batch_job and self.framework.should_submit_batch_job(case_id, result.get('overall_success', False)):
            self.logger.info(f"Submitting batch job for test case: {case_id}")
            batch_result = self.executor.submit_batch_job(case_id)
            result['batch_job'] = batch_result
        else:
            result['batch_job'] = {
                'success': False,
                'error': 'Skipped - test case did not complete successfully or batch job submission disabled'
            }
        
        return result
    
    def _handle_custom_scenario(self, test_dir: Path, scenario: Dict) -> Dict:
        """Handle custom/unknown scenarios - can be overridden by subclasses"""
        return {
            'scenario': 'unknown',
            'test_directory': str(test_dir),
            'overall_success': False,
            'error': f"Unknown scenario type: {scenario.get('type', 'undefined')}",
            'execution_logs': []
        }
    
    def run_multiple_test_cases(self, case_ids: List[str], submit_batch_job: bool = True) -> List[Dict]:
        """Execute multiple test cases"""
        results = []
        
        for case_id in case_ids:
            self.logger.info(f"Running test case {len(results) + 1}/{len(case_ids)}: {case_id}")
            result = self.run_specific_test_case(case_id, submit_batch_job)
            results.append(result)
            
            # Log result summary
            success = result.get('overall_success', False)
            status = "SUCCESS" if success else "Failed"
            self.logger.info(f"Test case {case_id}: {status}")
        
        self.test_results = results
        return results
    
    def run_all_tests(self, submit_batch_job: bool = True) -> List[Dict]:
        """Execute all available test cases"""
        all_cases = self.framework.list_test_cases()
        self.logger.info(f"Running all {len(all_cases)} test cases")
        return self.run_multiple_test_cases(all_cases, submit_batch_job)
    
    def run_filtered_tests(self, pattern: str, submit_batch_job: bool = True) -> List[Dict]:
        """Execute test cases matching pattern"""
        matching_cases = self.framework.filter_test_cases_by_pattern(pattern)
        
        if not matching_cases:
            self.logger.warning(f"No test cases found matching pattern: {pattern}")
            return []
        
        self.logger.info(f"Running {len(matching_cases)} test cases matching '{pattern}'")
        return self.run_multiple_test_cases(matching_cases, submit_batch_job)
    
    def list_test_cases(self) -> List[str]:
        """Get list of available test cases"""
        return self.framework.list_test_cases()
    
    def get_test_case_info(self, case_id: str) -> Dict:
        """Get information about a specific test case"""
        return self.framework.get_test_case_info(case_id)
    
    def generate_summary_report(self) -> str:
        """Generate summary report of test results"""
        if not self.test_results:
            return "No test results available"
        
        total_tests = len(self.test_results)
        successful_tests = sum(1 for r in self.test_results if r.get('overall_success', False))
        failed_tests = total_tests - successful_tests
        
        report_lines = [
            "=" * 60,
            "CloudLookup Test Execution Summary",
            "=" * 60,
            f"Total Tests: {total_tests}",
            f"Successful: {successful_tests}",
            f"Failed: {failed_tests}",
            f"Success Rate: {(successful_tests/total_tests*100):.1f}%",
            "",
            "Test Results:",
            "-" * 40
        ]
        
        for result in self.test_results:
            case_id = result.get('test_case_id', 'Unknown')
            success = result.get('overall_success', False)
            status = "PASS" if success else "FAIL"
            scenario = result.get('scenario', 'Unknown')
            
            report_lines.append(f"{status} {case_id} (Scenario {scenario})")
            
            if not success and 'error' in result:
                report_lines.append(f"     Error: {result['error']}")
        
        return "\n".join(report_lines)
    
    def generate_detailed_report(self) -> str:
        """Generate detailed report including execution logs"""
        if not self.test_results:
            return "No test results available"
        
        report_lines = [
            "=" * 80,
            "CloudLookup Detailed Test Report",
            f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 80,
            ""
        ]
        
        for i, result in enumerate(self.test_results, 1):
            case_id = result.get('test_case_id', 'Unknown')
            success = result.get('overall_success', False)
            scenario = result.get('scenario', 'Unknown')
            
            report_lines.extend([
                f"Test Case {i}: {case_id}",
                "-" * 50,
                f"Scenario: {scenario}",
                f"Status: {'SUCCESS' if success else 'Failed'}",
                f"Directory: {result.get('test_directory', 'Unknown')}",
                ""
            ])
            
            # Add execution details
            if 'validation_results' in result and result['validation_results']:
                report_lines.append("Validation Results:")
                for val in result['validation_results']:
                    status = "" if val.get('match', False) else ""
                    report_lines.append(f"  {status} {val.get('file', 'Unknown')}: "
                                      f"File({val.get('file_count', 0)}) vs "
                                      f"DB({val.get('exists_count', 0)})")
                report_lines.append("")
            
            # Add error if present
            if 'error' in result:
                report_lines.extend([
                    f"Error: {result['error']}",
                    ""
                ])
            
            # Add execution logs (last 10 lines)
            if 'execution_logs' in result and result['execution_logs']:
                report_lines.extend([
                    "Recent Execution Logs:",
                    "```"
                ])
                for log in result['execution_logs'][-10:]:
                    report_lines.append(f"  {log}")
                report_lines.extend([
                    "```",
                    ""
                ])
            
            report_lines.append("-" * 80)
            report_lines.append("")
        
        return "\n".join(report_lines)
    
    def generate_html_report(self) -> str:
        """Generate HTML report for test results"""
        if not self.test_results:
            return "<html><body><h1>No test results available</h1></body></html>"
        
        total_tests = len(self.test_results)
        successful_tests = sum(1 for r in self.test_results if r.get('overall_success', False))
        
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>CloudLookup Test Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .header {{ background-color: #f0f0f0; padding: 20px; border-radius: 5px; }}
        .summary {{ margin: 20px 0; }}
        .test-case {{ border: 1px solid #ddd; margin: 10px 0; padding: 15px; border-radius: 5px; }}
        .success {{ border-left: 5px solid #4CAF50; }}
        .failure {{ border-left: 5px solid #f44336; }}
        .logs {{ background-color: #f9f9f9; padding: 10px; font-family: monospace; white-space: pre-wrap; }}
        .status-pass {{ color: #4CAF50; font-weight: bold; }}
        .status-fail {{ color: #f44336; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>CloudLookup Test Execution Report</h1>
        <p>Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}</p>
    </div>
    
    <div class="summary">
        <h2>Summary</h2>
        <p><strong>Total Tests:</strong> {total_tests}</p>
        <p><strong>Successful:</strong> {successful_tests}</p>
        <p><strong>Failed:</strong> {total_tests - successful_tests}</p>
        <p><strong>Success Rate:</strong> {(successful_tests/total_tests*100):.1f}%</p>
    </div>
    
    <div class="test-results">
        <h2>Test Results</h2>"""
        
        for result in self.test_results:
            case_id = result.get('test_case_id', 'Unknown')
            success = result.get('overall_success', False)
            scenario = result.get('scenario', 'Unknown')
            css_class = "success" if success else "failure"
            status_class = "status-pass" if success else "status-fail"
            status_text = "PASS" if success else "FAIL"
            
            html_content += f"""
        <div class="test-case {css_class}">
            <h3>{case_id} <span class="{status_class}">[{status_text}]</span></h3>
            <p><strong>Scenario:</strong> {scenario}</p>
            <p><strong>Directory:</strong> {result.get('test_directory', 'Unknown')}</p>"""
            
            if 'error' in result:
                html_content += f"<p><strong>Error:</strong> {result['error']}</p>"
            
            if 'execution_logs' in result and result['execution_logs']:
                logs = '\n'.join(result['execution_logs'][-10:])
                html_content += f'<div class="logs">{logs}</div>'
            
            html_content += "</div>"
        
        html_content += """
    </div>
</body>
</html>"""
        
        return html_content


# Backward compatibility alias
AutomationFramework = CloudLookupExecutionTests
