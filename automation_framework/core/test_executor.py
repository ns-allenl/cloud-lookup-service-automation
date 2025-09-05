"""
Test Case Executor Module - Handles test execution logic
"""
import os
import sys
import json
import time
import logging
import subprocess
from pathlib import Path
from typing import Dict, List
from .data_manager import DataManager


class TestCaseExecutor:
    """Executes test scenarios and manages batch jobs"""
    
    def __init__(self, data_manager: DataManager, batch_config: Dict = None):
        self.data_manager = data_manager
        self.batch_config = batch_config or {}
        self.logger = logging.getLogger(__name__)
        
    def execute_scenario_1(self, test_dir: Path) -> Dict:
        """Execute simple test scenario (delete then upload)"""
        self.logger.info(f"Executing scenario 1 for: {test_dir}")
        
        result = {
            'scenario': '1',
            'test_directory': str(test_dir),
            'delete_success': False,
            'upload_success': False,
            'overall_success': False,
            'validation_results': [],
            'execution_logs': []
        }
        
        try:
            # Step 1: Delete existing data
            self.logger.info("Step 1: Deleting existing data...")
            delete_success = self.data_manager.execute_script(
                self.data_manager.d_script, 
                str(test_dir)
            )
            result['delete_success'] = delete_success
            
            if not delete_success:
                result['error'] = "Delete operation failed"
                result['execution_logs'] = self.data_manager.get_execution_logs()
                return result
            
            # Step 2: Upload new data
            self.logger.info("Step 2: Uploading new data...")
            upload_success = self.data_manager.execute_script(
                self.data_manager.c_script, 
                str(test_dir)
            )
            result['upload_success'] = upload_success
            
            if not upload_success:
                result['error'] = "Upload operation failed"
                result['execution_logs'] = self.data_manager.get_execution_logs()
                return result
            
            # Step 3: Submit batch job (before validation)
            self.logger.info("Step 3: Submitting batch job...")
            batch_result = self.submit_batch_job(test_dir.name)
            result['batch_job'] = batch_result
            
            if not batch_result.get('success', False):
                result['error'] = f"Batch job submission failed: {batch_result.get('error', 'Unknown error')}"
                result['execution_logs'] = self.data_manager.get_execution_logs()
                return result
            
            # Step 4: Validate data upload
            self.logger.info("Step 4: Validating data upload...")
            validation_results = self.data_manager.validate_data_upload(test_dir)
            result['validation_results'] = validation_results
            
            # Check if all validations passed
            all_valid = all(v.get('match', False) for v in validation_results)
            result['overall_success'] = delete_success and upload_success and batch_result.get('success', False) and all_valid
            
            # Get execution logs
            result['execution_logs'] = self.data_manager.get_execution_logs()
            
            if result['overall_success']:
                self.logger.info(" Scenario 1 completed successfully")
            else:
                self.logger.warning("Scenario 1 completed with validation issues")
                
        except Exception as e:
            self.logger.error(f"Error in scenario 1: {e}")
            result['error'] = str(e)
            result['execution_logs'] = self.data_manager.get_execution_logs()
        
        return result
    
    def execute_scenario_2(self, test_dir: Path) -> Dict:
        """Execute complex test scenario (DB + Update folders)"""
        self.logger.info(f"Executing scenario 2 for: {test_dir}")
        
        result = {
            'scenario': '2',
            'test_directory': str(test_dir),
            'db_upload_success': False,
            'delete_success': False,
            'update_upload_success': False,
            'overall_success': False,
            'validation_results': [],
            'execution_logs': []
        }
        
        try:
            # Find DB and Update folders
            db_folders = list(test_dir.rglob("DDB")) + list(test_dir.rglob("DB"))
            update_folders = list(test_dir.rglob("Update"))
            
            if not db_folders:
                result['error'] = "No DDB/DB folder found"
                return result
            
            if not update_folders:
                result['error'] = "No Update folder found"
                return result
            
            db_folder = db_folders[0]
            update_folder = update_folders[0]
            
            # Step 1: Upload initial DB data
            self.logger.info("Step 1: Uploading initial DB data...")
            db_upload_success = self.data_manager.execute_script(
                self.data_manager.c_script,
                str(db_folder)
            )
            result['db_upload_success'] = db_upload_success
            
            if not db_upload_success:
                result['error'] = "DB upload operation failed"
                result['execution_logs'] = self.data_manager.get_execution_logs()
                return result
            
            # Step 2: Delete data related to Update folder
            self.logger.info("Step 2: Deleting data for update...")
            delete_success = self.data_manager.execute_script(
                self.data_manager.d_script,
                str(update_folder)
            )
            result['delete_success'] = delete_success
            
            # Step 3: Upload update data
            self.logger.info("Step 3: Uploading update data...")
            update_upload_success = self.data_manager.execute_script(
                self.data_manager.c_script,
                str(update_folder)
            )
            result['update_upload_success'] = update_upload_success
            
            if not update_upload_success:
                result['error'] = "Update upload operation failed"
                result['execution_logs'] = self.data_manager.get_execution_logs()
                return result
            
            # Step 4: Submit batch job (before validation)
            self.logger.info("Step 4: Submitting batch job...")
            batch_result = self.submit_batch_job(test_dir.name)
            result['batch_job'] = batch_result
            
            if not batch_result.get('success', False):
                result['error'] = f"Batch job submission failed: {batch_result.get('error', 'Unknown error')}"
                result['execution_logs'] = self.data_manager.get_execution_logs()
                return result
            
            # Step 5: Validate final data state
            self.logger.info("Step 5: Validating final data state...")
            validation_results = self.data_manager.validate_data_upload(update_folder)
            result['validation_results'] = validation_results
            
            # Check overall success
            all_valid = all(v.get('match', False) for v in validation_results)
            result['overall_success'] = (db_upload_success and 
                                       delete_success and 
                                       update_upload_success and 
                                       batch_result.get('success', False) and
                                       all_valid)
            
            # Get execution logs
            result['execution_logs'] = self.data_manager.get_execution_logs()
            
            if result['overall_success']:
                self.logger.info(" Scenario 2 completed successfully")
            else:
                self.logger.warning("Scenario 2 completed with issues")
                
        except Exception as e:
            self.logger.error(f"Error in scenario 2: {e}")
            result['error'] = str(e)
            result['execution_logs'] = self.data_manager.get_execution_logs()
        
        return result
    
    def submit_batch_job(self, case_id: str) -> Dict:
        """Submit batch job for test case"""
        self.logger.info(f"Submitting batch job for case: {case_id}")
        
        result = {
            'success': False,
            'job_id': None,
            'error': None
        }
        
        try:
            # Load batch job configuration
            batch_timeout = self.batch_config.get('batch_job_timeout', 300)
            
            # Prepare batch job submission
            batch_script_path = self.data_manager.project_root / "test_data_transfer_scripts" / "submit_batch_job.py"
            
            if not batch_script_path.exists():
                result['error'] = f"Batch job script not found: {batch_script_path}"
                return result
            
            # Execute batch job submission
            cmd = [
                sys.executable, 
                str(batch_script_path), 
                "--case-id", case_id,
                "--timeout", str(batch_timeout)
            ]
            
            process_result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=batch_timeout,
                cwd=str(self.data_manager.project_root)
            )
            
            if process_result.returncode == 0:
                # Parse job ID from output if available
                output_lines = process_result.stdout.strip().split('\n')
                for line in output_lines:
                    if 'job_id:' in line.lower():
                        result['job_id'] = line.split(':')[-1].strip()
                        break
                
                result['success'] = True
                self.logger.info(f" Batch job submitted successfully for {case_id}")
                
                # Add batch job output to execution logs for detailed reporting
                if self.batch_config.get('logging', {}).get('log_batch_results', True):
                    self.logger.info(f"Batch job output: {process_result.stdout}")
                    # Parse and add detailed batch job info to execution logs
                    output_lines = process_result.stdout.strip().split('\n')
                    for line in output_lines:
                        if line.strip():
                            self.data_manager.add_execution_log(f"Batch Job: {line.strip()}")
                    
            else:
                result['error'] = f"Batch job failed: {process_result.stderr}"
                self.logger.error(f"Batch job submission failed for {case_id}: {result['error']}")
                
        except subprocess.TimeoutExpired:
            result['error'] = f"Batch job submission timed out after {batch_timeout} seconds"
            self.logger.error(f"Batch job submission timeout for {case_id}")
            
        except Exception as e:
            result['error'] = f"Unexpected error: {str(e)}"
            self.logger.error(f" Batch job submission error for {case_id}: {e}")
        
        return result
    
    def validate_test_case(self, case_id: str, test_dir: Path) -> bool:
        """Validate if test case can be executed"""
        if not test_dir.exists():
            self.logger.error(f"Test directory does not exist: {test_dir}")
            return False
        
        scenario = self.data_manager.analyze_test_directory(test_dir)
        if scenario["type"] is None:
            self.logger.error(f"Cannot determine scenario type for: {test_dir}")
            return False
        
        # Check if required scripts exist
        if not self.data_manager.c_script.exists():
            self.logger.error(f"Upload script not found: {self.data_manager.c_script}")
            return False
        
        if not self.data_manager.d_script.exists():
            self.logger.error(f"Delete script not found: {self.data_manager.d_script}")
            return False
        
        return True
