#!/usr/bin/env python3
"""
Batch Job Submission Script for CloudLookup Test Framework
"""

import argparse
import sys
import json
import time
import yaml
import boto3
from datetime import datetime
from pathlib import Path

# -------------------------------
# --- 載入 YAML 配置 ---
# -------------------------------
def load_config():
    """Load batch job configuration from YAML file"""
    config_path = Path(__file__).parent.parent / "automation_framework" / "configs" / "batch_job_config.yaml"
    
    if not config_path.exists():
        print(f"Warning: Batch job config file not found at {config_path}, using defaults")
        return {
            'batch_job_timeout': 300,
            'enable_batch_job_submission': True,
            'logging': {
                'log_submission_attempts': True,
                'log_batch_results': True
            }
        }
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            return config
    except Exception as e:
        print(f"Error loading batch config file {config_path}: {e}")
        return {
            'batch_job_timeout': 300,
            'enable_batch_job_submission': True,
            'logging': {
                'log_submission_attempts': True,
                'log_batch_results': True
            }
        }

# Load batch job configuration
batch_config = load_config()


def submit_batch_job(case_id: str, timeout: int = None):
    """
    Submit a batch job for the given test case
    
    Args:
        case_id: Test case identifier
        timeout: Timeout in seconds (if None, uses config default)
    
    Returns:
        dict: Result with success status and job_id
    """
    # Use timeout from config if not provided
    if timeout is None:
        timeout = batch_config.get('batch_job_timeout', 300)
    
    # Check if batch job submission is enabled
    if not batch_config.get('enable_batch_job_submission', True):
        return {
            "success": False,
            "error": "Batch job submission is disabled in configuration",
            "case_id": case_id,
            "submitted_at": datetime.now().isoformat()
        }
    
    if batch_config.get('logging', {}).get('log_submission_attempts', True):
        print(f"Submitting batch job for test case: {case_id}")
        print(f"Timeout: {timeout} seconds")
    
    # Simulate batch job submission
    # In a real implementation, this would:
    # 1. Connect to your batch job system (e.g., AWS Batch, Kubernetes Jobs, etc.)
    # 2. Submit the job with the test case parameters
    # 3. Return the job ID
    
    try:
        # Get AWS Batch configuration
        aws_batch_config = batch_config.get('aws_batch', {})
        aws_credentials = batch_config.get('aws_credentials', {})
        
        if not aws_batch_config:
            return {
                "success": False,
                "error": "AWS Batch configuration not found in batch_job_config.yaml",
                "case_id": case_id,
                "submitted_at": datetime.now().isoformat()
            }
        
        # Initialize AWS Batch client
        try:
            batch_client = boto3.client(
                'batch',
                region_name=aws_credentials.get('region', 'us-east-1'),
                aws_access_key_id=aws_credentials.get('access_key_id'),
                aws_secret_access_key=aws_credentials.get('secret_access_key'),
                aws_session_token=aws_credentials.get('session_token')
            )
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to initialize AWS Batch client: {str(e)}",
                "case_id": case_id,
                "submitted_at": datetime.now().isoformat()
            }
        
        job_name = aws_batch_config.get('job_name', 'url-merge-job')
        job_definition = aws_batch_config.get('job_definition')
        job_queue = aws_batch_config.get('job_queue')
        
        # Prepare environment variables for the job
        environment_vars = [
            {'name': 'TEST_CASE_ID', 'value': case_id},
            {'name': 'INTERVAL_HOURS', 'value': str(batch_config.get('default_interval_hours', 1))},
            {'name': 'BATCH_TIMEOUT', 'value': str(timeout)}
        ]
        
        # Add database configuration - using exact names from working config
        databases = batch_config.get('databases', {})
        
        # PostgreSQL configuration (URLF)
        if databases.get('postgres'):
            postgres = databases['postgres']
            environment_vars.extend([
                {'name': 'URLF_ENDPOINT', 'value': postgres.get('host', '')},
                {'name': 'URLF_PORT', 'value': str(postgres.get('port', 5432))},
                {'name': 'URLF_DB_NAME', 'value': postgres.get('dbname', '')},
                {'name': 'URLF_DB_USER', 'value': postgres.get('user', '')},
                {'name': 'URLF_DB_PASSWORD', 'value': postgres.get('password', '')}
            ])
        
        # MySQL configuration (URLC)
        if databases.get('mysql'):
            mysql = databases['mysql']
            environment_vars.extend([
                {'name': 'URLC_ENDPOINT', 'value': mysql.get('host', '')},
                {'name': 'URLC_PORT', 'value': str(mysql.get('port', 3306))},
                {'name': 'URLC_DB_NAME', 'value': mysql.get('db', '')},
                {'name': 'URLC_DB_USER', 'value': mysql.get('user', '')},
                {'name': 'URLC_DB_PASSWORD', 'value': mysql.get('password', '')}
            ])
        
        # Redshift configuration
        redshift_config = batch_config.get('redshift_config', {})
        if redshift_config:
            environment_vars.extend([
                {'name': 'REDSHIFT_S3_IAM_ROLE', 'value': redshift_config.get('s3_iam_role', '')},
                {'name': 'REDSHIFT_WORKGROUP_NAME', 'value': redshift_config.get('workgroup_name', '')},
                {'name': 'REDSHIFT_DB_NAME', 'value': databases.get('redshift', {}).get('dbname', '')}
            ])
        
        # Add S3 configuration
        s3_config = batch_config.get('s3', {})
        if s3_config:
            environment_vars.extend([
                {'name': 'S3_BUCKET_NAME', 'value': s3_config.get('bucket_name', '')},
                {'name': 'S3_EXPORT_PATH_PREFIX', 'value': s3_config.get('export_path_prefix', '')},
                {'name': 'S3_BATCH_SIZE', 'value': str(s3_config.get('batch_size', 1000000))}
            ])
        
        # Add DynamoDB configuration
        dynamodb_config = batch_config.get('dynamodb', {})
        if dynamodb_config:
            environment_vars.extend([
                {'name': 'DDB_TABLE_NAME', 'value': dynamodb_config.get('table_name', '')},
                {'name': 'DDB_BATCH_SIZE', 'value': str(dynamodb_config.get('batch_size', 100))}
            ])
        
        
        # Add performance configuration
        performance_config = batch_config.get('performance', {})
        if performance_config:
            environment_vars.extend([
                {'name': 'SQL_DB_SOURCING_THREADS', 'value': str(performance_config.get('sql_db_sourcing_threads', 5))},
                {'name': 'S3_SOURCING_THREADS', 'value': str(performance_config.get('s3_sourcing_threads', 128))},
                {'name': 'DDB_MERGING_THREADS', 'value': str(performance_config.get('ddb_merging_threads', 128))}
            ])
        
        # Add data interval configuration
        data_interval = batch_config.get('data_interval', {})
        if data_interval:
            environment_vars.extend([
                {'name': 'SOURCE_DATA_INTERVAL_START', 'value': data_interval.get('start', '')},
                {'name': 'SOURCE_DATA_INTERVAL_END', 'value': data_interval.get('end', '')}
            ])
        
        # Add AWS region
        environment_vars.append({'name': 'AWS_REGION', 'value': aws_credentials.get('region', 'us-east-1')})
        
        # Submit the job
        try:
            response = batch_client.submit_job(
                jobName=job_name,
                jobQueue=job_queue,
                jobDefinition=job_definition,
                parameters={},
                containerOverrides={
                    'environment': environment_vars
                }
            )
            
            job_id = response['jobId']
            
            result = {
                "success": True,
                "job_id": job_id,
                "job_name": job_name,
                "case_id": case_id,
                "submitted_at": datetime.now().isoformat(),
                "timeout": timeout,
                "status": "submitted",
                "aws_response": response
            }
            
            if batch_config.get('logging', {}).get('log_batch_results', True):
                print(f"job_id: {job_id}")
                print(f"job_name: {job_name}")
                print(f"Batch job submitted successfully for {case_id}")
                print(f"AWS Batch Job ID: {job_id}")
                print(f"Job Queue: {job_queue}")
                print(f"Job Definition: {job_definition}")
                print(f"Environment Variables: {len(environment_vars)} variables set")
            
            return result
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to submit AWS Batch job: {str(e)}",
                "case_id": case_id,
                "submitted_at": datetime.now().isoformat()
            }
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "case_id": case_id,
            "submitted_at": datetime.now().isoformat()
        }
        
        print(f"Error: {e}")
        return error_result


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Submit batch job for CloudLookup test case"
    )
    
    parser.add_argument(
        "--case-id", 
        required=True,
        help="Test case identifier"
    )
    
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Timeout in seconds (default: 300)"
    )
    
    parser.add_argument(
        "--output-format",
        choices=["json", "text"],
        default="text",
        help="Output format (default: text)"
    )
    
    args = parser.parse_args()
    
    # Submit the batch job
    result = submit_batch_job(args.case_id, args.timeout)
    
    # Output result
    if args.output_format == "json":
        print(json.dumps(result, indent=2))
    else:
        if result["success"]:
            print(f"SUCCESS: Batch job submitted with ID {result['job_id']}")
        else:
            print(f"FAILED: {result['error']}")
            sys.exit(1)


if __name__ == "__main__":
    main()
