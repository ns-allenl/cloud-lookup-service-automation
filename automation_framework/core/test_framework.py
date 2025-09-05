"""
CloudLookup Test Framework - Core functionality only
Provides tools and utilities for test case management without execution logic
"""
import os
import time
import yaml
import logging
from pathlib import Path
from typing import Dict, List
from .data_manager import DataManager


class TestFramework:
    """Core test framework - provides utilities without execution logic"""
    
    def __init__(self, project_root: str = None):
        if project_root is None:
            project_root = os.getcwd()
            
        self.project_root = Path(project_root)
        self.data_manager = DataManager(project_root)
        self.logger = logging.getLogger(__name__)
        
        # Load configuration
        self.config = self._load_config()
        self.batch_config = self._load_batch_config()
        
        # Discover available test cases
        self.available_test_cases = self.discover_test_cases()
    
    def _load_config(self) -> Dict:
        """Load test configuration"""
        config_path = self.project_root / "automation_framework" / "configs" / "test_config.yaml"
        
        if not config_path.exists():
            self.logger.warning(f"Test config file not found at {config_path}")
            return {}
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                self.logger.info(f"Loaded test config from {config_path}")
                return config
        except Exception as e:
            self.logger.error(f"Error loading test config: {e}")
            return {}

    def _load_batch_config(self) -> Dict:
        """Load batch job configuration"""
        batch_config_path = self.project_root / "automation_framework" / "configs" / "batch_job_config.yaml"
        
        if not batch_config_path.exists():
            self.logger.warning(f"Batch config file not found at {batch_config_path}")
            return {
                'logging': {
                    'log_submission_attempts': True,
                    'log_batch_results': True
                },
                'batch_job_timeout': 300,
                'enable_batch_job_submission': True
            }
        
        try:
            with open(batch_config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                self.logger.info(f"Loaded batch config from {batch_config_path}")
                return config
        except Exception as e:
            self.logger.error(f"Error loading batch config: {e}")
            return {
                'logging': {
                    'log_submission_attempts': True,
                    'log_batch_results': True
                },
                'batch_job_timeout': 300,
                'enable_batch_job_submission': True
            }
    
    def discover_test_cases(self) -> Dict[str, Path]:
        """Discover all available test cases from test_data directory"""
        test_cases = {}
        test_data_root = self.project_root / "test_data"
        
        if not test_data_root.exists():
            self.logger.warning(f"Test data directory not found: {test_data_root}")
            return test_cases
        
        for item in test_data_root.iterdir():
            if item.is_dir():
                test_cases[item.name] = item
                
        self.logger.info(f"Discovered {len(test_cases)} test cases")
        return test_cases
    
    def get_test_case_path(self, case_id: str) -> Path:
        """Get path for specific test case"""
        if case_id not in self.available_test_cases:
            raise ValueError(f"Test case '{case_id}' not found")
        return self.available_test_cases[case_id]
    
    def validate_test_case_exists(self, case_id: str) -> bool:
        """Check if test case exists"""
        return case_id in self.available_test_cases
    
    def list_test_cases(self) -> List[str]:
        """Get list of all available test case IDs"""
        return sorted(self.available_test_cases.keys())
    
    def get_test_case_info(self, case_id: str) -> Dict:
        """Get detailed information about a test case"""
        if not self.validate_test_case_exists(case_id):
            return {"error": f"Test case '{case_id}' not found"}
        
        test_dir = self.get_test_case_path(case_id)
        scenario = self.data_manager.analyze_test_directory(test_dir)
        
        # Get file counts
        data_files = self.data_manager.get_data_files_from_directory(test_dir)
        total_records = sum(self.data_manager.count_records_in_file(f) for f in data_files)
        
        return {
            "case_id": case_id,
            "path": str(test_dir),
            "scenario_type": scenario.get("type", "unknown"),
            "data_files": len(data_files),
            "total_records": total_records,
            "subdirectories": len(scenario.get("subdirs", [])),
            "files": [f.name for f in data_files]
        }
    
    def get_available_scenarios(self) -> List[str]:
        """Get list of available scenario types"""
        scenarios = set()
        for case_id in self.available_test_cases:
            test_dir = self.get_test_case_path(case_id)
            scenario = self.data_manager.analyze_test_directory(test_dir)
            if scenario.get("type"):
                scenarios.add(scenario["type"])
        
        return sorted(scenarios)
    
    def filter_test_cases_by_pattern(self, pattern: str) -> List[str]:
        """Filter test cases by pattern"""
        import fnmatch
        matching_cases = []
        
        for case_id in self.available_test_cases:
            if fnmatch.fnmatch(case_id.lower(), pattern.lower()):
                matching_cases.append(case_id)
        
        return matching_cases
    
    def get_config_value(self, key: str, default=None):
        """Get configuration value"""
        return self.config.get(key, default)
    
    def get_batch_config_value(self, key: str, default=None):
        """Get batch configuration value"""
        return self.batch_config.get(key, default)
    
    def should_submit_batch_job(self, case_id: str, success: bool = True) -> bool:
        """Determine if batch job should be submitted"""
        return self.batch_config.get('enable_batch_job_submission', True)
    
    def get_script_paths(self) -> Dict[str, Path]:
        """Get paths to execution scripts"""
        return {
            'upload_script': self.data_manager.c_script,
            'delete_script': self.data_manager.d_script,
            'scripts_directory': self.data_manager.scripts_path
        }
    
    def validate_environment(self) -> Dict[str, bool]:
        """Validate test environment setup"""
        checks = {}
        
        # Check if test data directory exists
        checks['test_data_exists'] = (self.project_root / "test_data").exists()
        
        # Check if scripts exist
        checks['upload_script_exists'] = self.data_manager.c_script.exists()
        checks['delete_script_exists'] = self.data_manager.d_script.exists()
        
        # Check if configuration files exist
        checks['test_config_exists'] = (self.project_root / "automation_framework" / "configs" / "test_config.yaml").exists()
        checks['batch_config_exists'] = (self.project_root / "automation_framework" / "configs" / "batch_job_config.yaml").exists()
        
        # Check if test cases were discovered
        checks['test_cases_found'] = len(self.available_test_cases) > 0
        
        return checks
    
    def get_environment_status(self) -> str:
        """Get human-readable environment status"""
        checks = self.validate_environment()
        passed = sum(checks.values())
        total = len(checks)
        
        status_lines = [f"Environment Status: {passed}/{total} checks passed"]
        
        for check, result in checks.items():
            icon = "" if result else ""
            status_lines.append(f"  {icon} {check.replace('_', ' ').title()}")
        
        return "\n".join(status_lines)


# Import TestCaseExecutor for AutomationFramework
from .test_executor import TestCaseExecutor


class AutomationFramework:
    """
    Backward compatibility wrapper around CloudLookupExecutionTests
    
    This class is maintained for backward compatibility only.
    New code should use CloudLookupExecutionTests directly.
    """
    
    def __init__(self, project_root: str = None):
        # Set project root first
        if project_root is None:
            project_root = str(Path.cwd())
        self.project_root = Path(project_root)
        
        # Initialize core framework
        self.framework = TestFramework(project_root)
        
        # Initialize executor
        self.executor = TestCaseExecutor(self.framework.data_manager, self.framework.batch_config)
        self.test_results = []
        
        # Maintain backward compatibility by exposing old attribute names
        self.manager = self.framework.data_manager
        self.available_test_cases = self.framework.available_test_cases
        self.batch_config = self.framework.batch_config
    
    def discover_test_cases(self) -> Dict[str, Path]:
        """DEPRECATED: Use framework.discover_test_cases() instead"""
        return self.framework.discover_test_cases()
    
    def _should_submit_batch_job(self, test_case_id: str, overall_success: bool) -> bool:
        """DEPRECATED: Use framework.should_submit_batch_job() instead"""
        return self.framework.should_submit_batch_job(test_case_id, overall_success)
    
    def submit_batch_job(self, case_id: str) -> Dict:
        """DEPRECATED: Use executor.submit_batch_job() instead"""
        return self.executor.submit_batch_job(case_id)
    
    def run_test_scenario_1(self, test_dir: Path) -> Dict:
        """DEPRECATED: Use executor.execute_scenario_1() instead"""
        return self.executor.execute_scenario_1(test_dir)
    
    def run_test_scenario_2(self, test_dir: Path) -> Dict:
        """DEPRECATED: Use executor.execute_scenario_2() instead"""
        return self.executor.execute_scenario_2(test_dir)
    
    def generate_report(self) -> str:
        """DEPRECATED: Use generate_summary_report() instead"""
        return self._generate_summary_report()
    
    def _generate_summary_report(self) -> str:
        """Generate detailed summary report for backward compatibility"""
        if not self.test_results:
            return "No test results available"
        
        total_tests = len(self.test_results)
        successful_tests = sum(1 for r in self.test_results if r.get('overall_success', False))
        failed_tests = total_tests - successful_tests
        
        report_lines = [
            "=" * 80,
            "CloudLookup Test Execution Summary",
            f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 80,
            f"Total Tests: {total_tests}",
            f"Successful: {successful_tests}",
            f"Failed: {failed_tests}",
            f"Success Rate: {(successful_tests/total_tests*100):.1f}%",
            "",
            "Detailed Test Results:",
            "-" * 80
        ]
        
        for i, result in enumerate(self.test_results, 1):
            case_id = result.get('test_case_id', 'Unknown')
            success = result.get('overall_success', False)
            status = "PASS" if success else "FAIL"
            scenario = result.get('scenario', 'Unknown')
            
            report_lines.extend([
                f"",
                f"Test {i}: {case_id}",
                f"Status: {status}",
                f"Scenario: {scenario}",
                f"Directory: {result.get('test_directory', 'Unknown')}"
            ])
            
            # Add operation status details
            if 'delete_success' in result:
                delete_status = "SUCCESS" if result.get('delete_success', False) else "Failed"
                report_lines.append(f"Delete Operation: {delete_status}")
            
            if 'upload_success' in result:
                upload_status = "SUCCESS" if result.get('upload_success', False) else "Failed"
                report_lines.append(f"Upload Operation: {upload_status}")
            
            if 'db_upload_success' in result:
                db_upload_status = "SUCCESS" if result.get('db_upload_success', False) else "Failed"
                report_lines.append(f"DB Upload Operation: {db_upload_status}")
            
            if 'update_upload_success' in result:
                update_upload_status = "SUCCESS" if result.get('update_upload_success', False) else "Failed"
                report_lines.append(f"Update Upload Operation: {update_upload_status}")
            
            # Add validation results
            if 'validation_results' in result and result['validation_results']:
                report_lines.append("Validation Results:")
                for val in result['validation_results']:
                    val_status = "" if val.get('match', False) else ""
                    report_lines.append(f"  {val_status} {val.get('file', 'Unknown')}: File({val.get('file_count', 0)}) vs DB({val.get('exists_count', 0)})")
            
            # Add batch job status
            if 'batch_job' in result and result['batch_job']:
                batch_job = result['batch_job']
                batch_status = "SUCCESS" if batch_job.get('success', False) else "Failed/Skipped"
                batch_text = f"Batch Job: {batch_status}"
                if batch_job.get('job_id'):
                    batch_text += f" (ID: {batch_job['job_id']})"
                report_lines.append(batch_text)
                if batch_job.get('error'):
                    report_lines.append(f"  Error: {batch_job['error']}")
            
            # Add error if present
            if 'error' in result:
                report_lines.append(f"Error: {result['error']}")
            
            # Add recent execution logs
            if 'execution_logs' in result and result['execution_logs']:
                report_lines.extend([
                    "Recent Execution Logs:",
                    "```"
                ])
                for log in result['execution_logs'][-10:]:  # Show last 10 logs
                    report_lines.append(f"  {log}")
                report_lines.extend([
                    "```"
                ])
            
            report_lines.append("-" * 80)
        
        return "\n".join(report_lines)
    
    def run_specific_test_case(self, case_id: str, submit_batch_job: bool = True) -> Dict:
        """Execute a specific test case for backward compatibility"""
        if case_id not in self.available_test_cases:
            return {
                'test_case_id': case_id,
                'overall_success': False,
                'error': f"Test case '{case_id}' not found"
            }
        
        test_dir = self.available_test_cases[case_id]
        
        if not self.executor.validate_test_case(case_id, test_dir):
            return {
                'test_case_id': case_id,
                'overall_success': False,
                'error': 'Test case validation failed'
            }
        
        self.framework.data_manager.clear_execution_logs()
        scenario = self.framework.data_manager.analyze_test_directory(test_dir)
        
        if scenario["type"] == "simple":
            result = self.executor.execute_scenario_1(test_dir)
        elif scenario["type"] == "db_update":
            result = self.executor.execute_scenario_2(test_dir)
        else:
            result = {
                'scenario': 'unknown',
                'test_directory': str(test_dir),
                'overall_success': False,
                'error': f"Unknown scenario type: {scenario.get('type', 'undefined')}",
                'execution_logs': []
            }
        
        result['test_case_id'] = case_id
        result['test_directory'] = str(test_dir)
        
        # Batch job is now integrated into the test execution flow
        # No need to submit separately here
        
        # Add result to test_results list for report generation
        self.test_results.append(result)
        
        return result
    
    def run_multiple_test_cases(self, case_ids: List[str], submit_batch_job: bool = True) -> List[Dict]:
        """Execute multiple test cases for backward compatibility"""
        results = []
        for case_id in case_ids:
            result = self.run_specific_test_case(case_id, submit_batch_job)
            results.append(result)
        
        self.test_results = results
        return results
    
    def run_all_tests(self, submit_batch_job: bool = True) -> List[Dict]:
        """Execute all available test cases for backward compatibility"""
        all_cases = list(self.available_test_cases.keys())
        return self.run_multiple_test_cases(all_cases, submit_batch_job)
    
    def list_test_cases(self) -> List[str]:
        """Get list of available test cases for backward compatibility"""
        return sorted(self.available_test_cases.keys())
    
    def generate_html_report(self) -> str:
        """Generate HTML report using the full execution tests implementation"""
        # Import CloudLookupExecutionTests using absolute import to avoid circular import issues
        import sys
        from pathlib import Path
        
        # Add automation_framework to sys.path if not already there
        framework_path = self.project_root / "automation_framework"
        if str(framework_path) not in sys.path:
            sys.path.insert(0, str(framework_path))
        
        try:
            from tests.execution_tests import CloudLookupExecutionTests
        except ImportError:
            # Fallback: create HTML report inline
            return self._generate_inline_html_report()
        
        # Create a temporary execution tests instance with our results
        temp_execution_tests = CloudLookupExecutionTests(str(self.project_root))
        temp_execution_tests.test_results = self.test_results
        
        # Use the full HTML report generation
        return temp_execution_tests.generate_html_report()
    
    def _generate_inline_html_report(self) -> str:
        """Generate pytest-html style report for business tests"""
        if not self.test_results:
            return "<html><body><h1>No test results available</h1></body></html>"
        
        total_tests = len(self.test_results)
        successful_tests = sum(1 for r in self.test_results if r.get('overall_success', False))
        failed_tests = total_tests - successful_tests
        
        # Create pytest-html compatible data structure
        tests_data = []
        for result in self.test_results:
            case_id = result.get('test_case_id', 'Unknown')
            success = result.get('overall_success', False)
            
            # Create detailed log content
            log_content = []
            
            # Add operation details
            if 'delete_success' in result:
                delete_status = "SUCCESS" if result.get('delete_success', False) else "Failed"
                log_content.append(f"Delete Operation: {delete_status}")
            
            if 'upload_success' in result:
                upload_status = "SUCCESS" if result.get('upload_success', False) else "Failed"
                log_content.append(f"Upload Operation: {upload_status}")
            
            # Add validation results
            if 'validation_results' in result and result['validation_results']:
                log_content.append("")
                log_content.append("Validation Results:")
                for val in result['validation_results']:
                    val_status = " MATCH" if val.get('match', False) else " MISMATCH"
                    log_content.append(f"  {val_status} {val.get('file', 'Unknown')}: File({val.get('file_count', 0)}) vs DB({val.get('exists_count', 0)})")
            
            # Add batch job status and details
            if 'batch_job' in result and result['batch_job']:
                batch_job = result['batch_job']
                batch_status = "SUCCESS" if batch_job.get('success', False) else "Failed"
                log_content.append("")
                log_content.append(f"Batch Job: {batch_status}")
                
                # Add batch job details
                if batch_job.get('job_id'):
                    log_content.append(f"  Job ID: {batch_job['job_id']}")
                if batch_job.get('job_name'):
                    log_content.append(f"  Job Name: {batch_job['job_name']}")
                if batch_job.get('submitted_at'):
                    log_content.append(f"  Submitted At: {batch_job['submitted_at']}")
                if batch_job.get('timeout'):
                    log_content.append(f"  Timeout: {batch_job['timeout']} seconds")
                
                # Add AWS response details if available
                if batch_job.get('aws_response'):
                    aws_resp = batch_job['aws_response']
                    if 'jobId' in aws_resp:
                        log_content.append(f"  AWS Job ID: {aws_resp['jobId']}")
                    if 'jobName' in aws_resp:
                        log_content.append(f"  AWS Job Name: {aws_resp['jobName']}")
                
                if batch_job.get('error'):
                    log_content.append(f"  Error: {batch_job['error']}")
            
            # Add execution logs - separate script logs from batch job logs
            if 'execution_logs' in result and result['execution_logs']:
                script_logs = []
                batch_job_logs = []
                
                for log in result['execution_logs']:
                    if 'Batch Job:' in log:
                        batch_job_logs.append(log)
                    else:
                        script_logs.append(log)
                
                if script_logs:
                    log_content.append("")
                    log_content.append("Script Execution Logs:")
                    for log in script_logs:  # Show all script logs
                        log_content.append(f"  {log}")
                
                if batch_job_logs:
                    log_content.append("")
                    log_content.append("Batch Job Execution Logs:")
                    for log in batch_job_logs:
                        log_content.append(f"  {log}")
            
            # Add error details
            if 'error' in result:
                log_content.append("")
                log_content.append(f"Error: {result['error']}")
            
            tests_data.append({
                'testId': case_id,
                'result': 'Passed' if success else 'Failed',
                'duration': '0 ms',  # Business tests don't have duration
                'log': '\n'.join(log_content) if log_content else None,
                'directory': result.get('test_directory', 'Unknown'),
                'scenario': result.get('scenario', 'Unknown')
            })
        
        pytest_html_template = f"""<!DOCTYPE html>
<html>
  <head>
    <meta charset="utf-8"/>
    <title id="head-title">CloudLookup Test Report</title>
      <style type="text/css">body {{
  font-family: Helvetica, Arial, sans-serif;
  font-size: 12px;
  /* do not increase min-width as some may use split screens */
  min-width: 800px;
  color: #999;
}}

h1 {{
  font-size: 24px;
  color: black;
}}

h2 {{
  font-size: 16px;
  color: black;
}}

p {{
  color: black;
}}

a {{
  color: #999;
}}

table {{
  border-collapse: collapse;
}}

/******************************
 * SUMMARY INFORMATION
 ******************************/
#environment td {{
  padding: 5px;
  border: 1px solid #e6e6e6;
  vertical-align: top;
}}
#environment tr:nth-child(odd) {{
  background-color: #f6f6f6;
}}
#environment ul {{
  margin: 0;
  padding: 0 20px;
}}

/******************************
 * TEST RESULT COLORS
 ******************************/
span.passed,
.passed .col-result {{
  color: green;
}}

span.skipped,
span.xfailed,
span.rerun,
.skipped .col-result,
.xfailed .col-result,
.rerun .col-result {{
  color: orange;
}}

span.error,
span.failed,
span.xpassed,
.error .col-result,
.failed .col-result,
.xpassed .col-result {{
  color: red;
}}

.col-links__extra {{
  margin-right: 3px;
}}

/******************************
 * RESULTS TABLE
 *
 * 1. Table Layout
 * 2. Extra
 * 3. Sorting items
 *
 ******************************/
/*------------------
 * 1. Table Layout
 *------------------*/
#results-table {{
  border: 1px solid #e6e6e6;
  color: #999;
  font-size: 12px;
  width: 100%;
}}
#results-table th,
#results-table td {{
  padding: 5px;
  border: 1px solid #e6e6e6;
  text-align: left;
}}
#results-table th {{
  font-weight: bold;
}}

/*------------------
 * 2. Extra
 *------------------*/
.logwrapper {{
  max-height: 230px;
  overflow-y: scroll;
  background-color: #e6e6e6;
}}
.logwrapper.expanded {{
  max-height: none;
}}
.logwrapper.expanded .logexpander:after {{
  content: "collapse [-]";
}}
.logwrapper .logexpander {{
  z-index: 1;
  position: sticky;
  top: 10px;
  width: max-content;
  border: 1px solid;
  border-radius: 3px;
  padding: 5px 7px;
  margin: 10px 0 10px calc(100% - 80px);
  cursor: pointer;
  background-color: #e6e6e6;
}}
.logwrapper .logexpander:after {{
  content: "expand [+]";
}}
.logwrapper .logexpander:hover {{
  color: #000;
  border-color: #000;
}}
.logwrapper .log {{
  min-height: 40px;
  position: relative;
  top: -50px;
  height: calc(100% + 50px);
  border: 1px solid #e6e6e6;
  color: black;
  display: block;
  font-family: "Courier New", Courier, monospace;
  overflow-y: hidden;
  padding: 5px;
  white-space: pre-wrap;
}}

/*------------------
 * 3. Sorting items
 *------------------*/
.sortable {{
  cursor: pointer;
}}

.sortable.desc:after {{
  content: " ↓";
  font-size: 70%;
}}

.sortable:hover {{
  color: black;
}}

.sortable.asc:after {{
  content: " ↑";
  font-size: 70%;
}}

/******************************
 * SUMMARY TOGGLE
 ******************************/

#environment-header {{
  cursor: pointer;
}}

#environment-header:hover {{
  background-color: #d6eaf8;
}}

#environment-header h2 {{
  display: inline-block;
}}

#environment-header.collapsed h2:hover::after {{
  content: " [expand]";
  font-size: 50%;
}}

#environment-header h2:hover::after {{
  content: " [collapse]";
  font-size: 50%;
}}

.hidden {{
  display: none;
}}
      </style>
    
  </head>
  <body>
    <h1 id="title">CloudLookup Test Report</h1>
    <p>Report generated on {time.strftime('%d-%b-%Y at %H:%M:%S')} by CloudLookup Test Framework</p>
    <div id="environment-header" onclick="toggleEnvironment()">
      <h2>Environment</h2>
    </div>
    <table id="environment">
      <tr>
            <td>Test Type</td>
            <td>CloudLookup Business Tests</td>
      </tr>
        <tr>
            <td>Total Tests</td>
            <td>{total_tests}</td>
        </tr>
        <tr>
            <td>Passed</td>
            <td>{successful_tests}</td>
        </tr>
        <tr>
            <td>Failed</td>
            <td>{failed_tests}</td>
        </tr>
        <tr>
            <td>Success Rate</td>
            <td>{(successful_tests/total_tests*100):.1f}%</td>
        </tr>
    </table>
    
    <div>
      <input type="checkbox" checked="true" id="show_passed" />
      <label for="show_passed">Passed</label>
      <input type="checkbox" checked="true" id="show_failed" />
      <label for="show_failed">Failed</label>
      <input type="checkbox" checked="true" id="show_error" />
      <label for="show_error">Error</label>
      <input type="checkbox" checked="true" id="show_skipped" />
      <label for="show_skipped">Skipped</label>
    </div>
    
    <div>
        <h2>Summary</h2>
        <p>{successful_tests} passed, {failed_tests} failed</p>
    </div>

    <table id="results-table">
      <thead id="results-table-head">
        <tr>
          <th 但只是驗證測試結果的前一步lass="sortable" data-column-type="result">Result</th>
          <th class="sortable" data-column-type="testId">Test</th>
          <th class="sortable" data-column-type="duration">Duration</th>
          <th>Details</th>
        </tr>
        <tr hidden="true" class="not-found-message">
          <th colspan="4">No results found. Try to check the filters</th>
        </tr>
      </thead>
      <tbody id="results-tbody">
      </tbody>
    </table>"""
        
        # Create the JSON data for JavaScript
        import json
        tests_json = []
        for test in tests_data:
            test_id = test['testId'].replace(' ', '_').replace('/', '_').replace('.', '_')
            tests_json.append({
                'testId': test['testId'],
                'result': test['result'],
                'duration': test['duration'],
                'log': test['log'] if test['log'] else '',
                'directory': test['directory'],
                'scenario': test['scenario'],
                'id': test_id
            })
        
        tests_json_str = json.dumps(tests_json)
        
        # Add the JavaScript part (simplified version of pytest-html)
        javascript_code = f"""
      // Test data embedded directly to avoid JSON parsing issues
      const testData = {tests_json_str};
      
      function toggleEnvironment() {{
        const table = document.getElementById('environment');
        const header = document.getElementById('environment-header');
        table.classList.toggle('hidden');
        header.classList.toggle('collapsed');
      }}
      
      function renderTable() {{
        console.log('Rendering table with data:', testData);
        const tbody = document.getElementById('results-tbody');
        
        if (!testData || testData.length === 0) {{
          tbody.innerHTML = '<tr><td colspan="4">No test data available</td></tr>';
          return;
        }}
        
        testData.forEach(test => {{
          console.log('Processing test:', test.testId);
          
          // Main row
          const row = document.createElement('tr');
          row.className = test.result.toLowerCase() + ' results-table-row';
          row.innerHTML = 
            '<td class="col-result">' + test.result + '</td>' +
            '<td class="col-name">' + test.testId + '</td>' +
            '<td class="col-duration">' + test.duration + '</td>' +
            '<td class="col-links"><a href="#" class="details-link" data-test-id="' + test.id + '">Details</a></td>';
          tbody.appendChild(row);
          
          // Add click event listener
          const detailsLink = row.querySelector('.details-link');
          detailsLink.addEventListener('click', function(e) {{
            e.preventDefault();
            toggleLog(test.id);
          }});
          
          // Details row
          const detailsRow = document.createElement('tr');
          detailsRow.className = 'extra';
          detailsRow.id = 'extra-' + test.id;
          detailsRow.style.display = 'none';
          
          const logContent = 'Test Directory: ' + test.directory + '\\\\n' +
                           'Scenario: ' + test.scenario + '\\\\n\\\\n' +
                           (test.log || 'No additional details available.');
          
          detailsRow.innerHTML = 
            '<td class="extra" colspan="4">' +
              '<div class="logwrapper">' +
                '<div class="logexpander" data-test-id="' + test.id + '"></div>' +
                '<div class="log">' + logContent + '</div>' +
              '</div>' +
            '</td>';
          tbody.appendChild(detailsRow);
          
          // Add click event listener for log expander
          const logExpander = detailsRow.querySelector('.logexpander');
          logExpander.addEventListener('click', function() {{
            expandLog(test.id);
            }});
          }});
        
        console.log('Table rendered successfully');
        
        // Auto-expand failed tests
        testData.forEach(test => {{
          if (test.result === 'Failed') {{
            setTimeout(() => toggleLog(test.id), 100);
          }}
        }});
      }}
      
      function toggleLog(testId) {{
        console.log('Toggling log for:', testId);
        const row = document.getElementById('extra-' + testId);
        if (row) {{
          if (row.style.display === 'none' || row.style.display === '') {{
            row.style.display = 'table-row';
            console.log('Expanded log for:', testId);
          }} else {{
            row.style.display = 'none';
            console.log('Collapsed log for:', testId);
          }}
        }} else {{
          console.error('Could not find row for:', testId);
        }}
      }}
      
      function expandLog(testId) {{
        const wrapper = document.querySelector('#extra-' + testId + ' .logwrapper');
        if (wrapper) {{
          wrapper.classList.toggle('expanded');
        }}
      }}
      
      // Initialize on page load
      document.addEventListener('DOMContentLoaded', function() {{
        console.log('DOM loaded, initializing table');
        renderTable();
      }});
      
      // Fallback initialization
      window.addEventListener('load', function() {{
        console.log('Window loaded, checking table');
        const tbody = document.getElementById('results-tbody');
        if (tbody && tbody.children.length === 0) {{
          console.log('Table empty, re-rendering');
          renderTable();
        }}
      }});"""
        
        html_content = pytest_html_template + f"""
  </body>
  <footer>
    <script>
{javascript_code}
    </script>
  </footer>
</html>"""
        
        return html_content


# Export both old and new interfaces
__all__ = ['TestFramework', 'AutomationFramework']