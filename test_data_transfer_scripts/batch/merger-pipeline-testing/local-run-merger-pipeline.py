#!/usr/bin/env python3

import sys
import argparse
import boto3
import os
import time
import json
from dataclasses import dataclass, field
from typing import Dict, List, Any
from botocore.exceptions import ClientError, NoCredentialsError
from datetime import datetime, timezone, timedelta

# ---------- Constants ----------
BATCH_SECTION = "batch"
JOB_SECTION = "job"

# --- Configuration for Redshift ---
MAX_WAIT_CYCLES = 480  # Max wait cycles for Redshift query (approx. 16 minutes)

# Use a single set for all expected keys from the config file
EXPECTED_JOB_KEYS = {
    # Redshift Data Export Keys (now read directly from config)
    "redshift_s3_iam_role", "redshift_workgroup_name", "redshift_db_name",
    # Batch Submission Keys
    "job_definition", "job_queue", "job_name", "submit_region",
    # Job Environment Keys
    "urlf_endpoint", "urlf_port", "urlf_db_name", "urlf_db_user", "urlf_db_password",
    "urlc_endpoint", "urlc_port", "urlc_db_name", "urlc_db_user", "urlc_db_password",
    "s3_bucket_name", "s3_export_path_prefix", "s3_batch_size",
    "ddb_table_name", "ddb_batch_size",
    "sql_db_sourcing_threads", "s3_sourcing_threads", "ddb_merging_threads",
    # Local Execution Keys
    "aws_region",
    "source_data_interval_start",
    "source_data_interval_end",
    "query_limit"
}
OPTIONAL_JOB_KEYS = {"query_limit"}
SENSITIVE_KEYS = {"urlf_db_password", "urlc_db_password"}


# ---------- Redshift Data Fetcher Class ----------
class RSDataFetcher:
    """
    A class for executing SQL queries on Amazon Redshift and exporting data to S3.
    """
    def __init__(self, region_name):
        self.redshift_client = boto3.client('redshift-data', region_name=region_name)

    def export_data(self, db_name, wgroup_name, sql_statement, s3_bucket, iam_role):
        """
        Executes the UNLOAD command to export data from Redshift to S3.
        """
        escaped_sql = sql_statement.replace("'", "''")
        base_sql = f"""
        UNLOAD ('{escaped_sql}')
        TO '{s3_bucket}'
        IAM_ROLE '{iam_role}'
        FORMAT AS JSON
        PARALLEL OFF
        MAXFILESIZE AS 25 MB;
        """
        query_id = self._execute_sql_data_api(
            query_name="batch_script_sourcing_from_urlc_release",
            query=base_sql,
            db_name=db_name,
            workgroup_name=wgroup_name
        )
        return query_id

    def _execute_sql_data_api(self, query_name, query, db_name, workgroup_name):
        """
        Executes a SQL query and waits for it to complete.
        """
        print(f"--- Executing SQL query: {query_name} ---")
        print(f"Submitted UNLOAD command length: {len(query)}")
        try:
            res = self.redshift_client.execute_statement(
                Database=db_name,
                WorkgroupName=workgroup_name,
                Sql=query
            )
            query_id = res["Id"]
            print(f"Query submitted with ID: {query_id}")

            done = False
            attempts = 0
            while not done and attempts < MAX_WAIT_CYCLES:
                time.sleep(2)
                desc = self.redshift_client.describe_statement(Id=query_id)
                query_status = desc["Status"]

                if query_status == "FAILED":
                    raise Exception(f'SQL query failed: {query_id} - Error: {desc["Error"]}')
                elif query_status == "FINISHED":
                    print(f"Query finished successfully! Status: {query_status}, ID: {query_id}")
                    done = True
                else:
                    print(f"Query in progress... Status: {query_status} (Attempt: {attempts + 1})")
                attempts += 1

            if not done:
                raise Exception(f"Query timed out! Waited for more than {MAX_WAIT_CYCLES * 2} seconds. ID: {query_id}")
            return query_id
        except ClientError as e:
            print(f"Boto3 client error: {e}")
            raise


# ---------- Data Classes for Configuration Modeling ----------
@dataclass
class BatchSettings:
    """Holds AWS Batch submission settings, parsed from config."""
    job_queue: str
    job_definition: str
    submit_region: str
    job_name: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BatchSettings":
        required = {"job_queue", "job_definition", "submit_region"}
        missing = [k for k in required if k not in data]
        if missing:
            raise ValueError(f"Missing required batch keys in config: {', '.join(missing)}")
        job_name = data.get("job_name", f"batch-job-{int(time.time())}")
        return cls(**{k: data[k] for k in required}, job_name=job_name)

@dataclass
class JobConfig:
    """Holds environment variables for the job container."""
    values: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JobConfig":
        # Keys used by this script but not passed to the container
        script_only_keys = {
            "job_queue", "job_definition", "submit_region", "job_name",
            "redshift_db_name", "redshift_workgroup_name",
            "redshift_s3_iam_role"
        }
        job_specific_keys = EXPECTED_JOB_KEYS - script_only_keys

        required_keys = job_specific_keys - OPTIONAL_JOB_KEYS
        missing = [k for k in required_keys if k not in data]
        if missing:
            raise ValueError(f"Missing critical job keys in config: {', '.join(missing)}")

        filtered_values = {k: str(v) for k, v in data.items() if k in job_specific_keys}
        return cls(values=filtered_values)

    def as_environment_list(self) -> List[Dict[str, str]]:
        return [{'name': key.upper(), 'value': value} for key, value in self.values.items()]

# ---------- Utility Functions ----------
def parse_arguments() -> argparse.Namespace:
    """Parses command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Exports data from Redshift and then submits an AWS Batch Job.",
    )
    return parser.parse_args()

def load_config_from_env() -> Dict[str, str]:
    """Loads configuration from environment variables."""
    config = {}
    
    # AWS Batch settings
    config.update({
        'job_definition': os.environ.get('JOB_DEFINITION', ''),
        'job_queue': os.environ.get('JOB_QUEUE', ''),
        'job_name': os.environ.get('JOB_NAME', ''),
        'submit_region': os.environ.get('SUBMIT_REGION', ''),
        'aws_region': os.environ.get('AWS_REGION', 'us-east-1')
    })
    
    # Database settings
    config.update({
        'urlc_endpoint': os.environ.get('URLC_ENDPOINT', ''),
        'urlc_port': os.environ.get('URLC_PORT', ''),
        'urlc_db_name': os.environ.get('URLC_DB_NAME', ''),
        'urlc_db_user': os.environ.get('URLC_DB_USER', ''),
        'urlc_db_password': os.environ.get('URLC_DB_PASSWORD', ''),
        'urlf_endpoint': os.environ.get('URLF_ENDPOINT', ''),
        'urlf_port': os.environ.get('URLF_PORT', ''),
        'urlf_db_name': os.environ.get('URLF_DB_NAME', ''),
        'urlf_db_user': os.environ.get('URLF_DB_USER', ''),
        'urlf_db_password': os.environ.get('URLF_DB_PASSWORD', '')
    })
    
    # Redshift settings
    config.update({
        'redshift_s3_iam_role': os.environ.get('REDSHIFT_S3_IAM_ROLE', ''),
        'redshift_workgroup_name': os.environ.get('REDSHIFT_WORKGROUP_NAME', ''),
        'redshift_db_name': os.environ.get('REDSHIFT_DB_NAME', '')
    })
    
    # S3 settings
    config.update({
        's3_bucket_name': os.environ.get('S3_BUCKET_NAME', ''),
        's3_export_path_prefix': os.environ.get('S3_EXPORT_PATH_PREFIX', ''),
        's3_batch_size': os.environ.get('S3_BATCH_SIZE', '')
    })
    
    # DynamoDB settings
    config.update({
        'ddb_table_name': os.environ.get('DDB_TABLE_NAME', ''),
        'ddb_batch_size': os.environ.get('DDB_BATCH_SIZE', '')
    })
    
    # Performance settings
    config.update({
        'sql_db_sourcing_threads': os.environ.get('SQL_DB_SOURCING_THREADS', ''),
        's3_sourcing_threads': os.environ.get('S3_SOURCING_THREADS', ''),
        'ddb_merging_threads': os.environ.get('DDB_MERGING_THREADS', '')
    })
    
    # Data interval settings
    config.update({
        'source_data_interval_start': os.environ.get('SOURCE_DATA_INTERVAL_START', ''),
        'source_data_interval_end': os.environ.get('SOURCE_DATA_INTERVAL_END', '')
    })
    
    print("Configuration loaded from environment variables successfully.")
    return config

def clear_s3_folder(s3_client: Any, bucket_name: str, prefix: str):
    """
    Deletes all objects within a specified 'folder' (prefix) in an S3 bucket.
    """
    if not prefix.endswith('/'):
        prefix += '/'

    print(f"--- Clearing S3 folder: s3://{bucket_name}/{prefix} ---")
    try:
        # List all objects within the specified prefix
        response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=prefix)

        if 'Contents' not in response:
            print("Folder is already empty. Nothing to delete.")
            return

        # Prepare the list of objects for deletion
        objects_to_delete = [{'Key': obj['Key']} for obj in response['Contents']]
        print(f"Found {len(objects_to_delete)} object(s) to delete.")

        # Execute the delete operation
        delete_response = s3_client.delete_objects(
            Bucket=bucket_name,
            Delete={'Objects': objects_to_delete}
        )

        if 'Errors' in delete_response and delete_response['Errors']:
            print("ERROR: Some objects could not be deleted:")
            for error in delete_response['Errors']:
                print(f"  - Key: {error['Key']}, Code: {error['Code']}, Message: {error['Message']}")
        else:
            print("Successfully cleared the folder.")

    except ClientError as e:
        print(f"An AWS client error occurred while clearing S3 folder: {e}")
        raise

# ---------- Main Execution ----------
if __name__ == "__main__":
    args = parse_arguments()

    try:
        # 1. Load and Parse Configuration from Environment Variables
        print(">>> Loading configuration from environment variables")
        flat_config = load_config_from_env()
        print("Configuration loaded successfully.")

        # 2. Redshift Data Export Step
        print("\n" + "="*20 + " STEP 1: REDSHIFT DATA EXPORT " + "="*20)

        # 2a. Calculate time window
        print("--- Determining execution time window... ---")
        end_time_utc = datetime.fromisoformat(flat_config['source_data_interval_end'])
        interval_hours = int(flat_config.get('interval_hours', 1))
        start_time_utc = end_time_utc - timedelta(hours=interval_hours)
        print(f"Time window calculated: FROM {start_time_utc.isoformat()} TO {end_time_utc.isoformat()} ({interval_hours} hours)")

        # 2b. Get Redshift IAM role and S3 folder from config
        print("--- Reading Redshift IAM role and S3 folder from config file... ---")
        try:
            rs_iam_role = flat_config['redshift_s3_iam_role']
            s3_root_folder = flat_config['s3_export_path_prefix']
            print("Successfully read IAM Role and S3 Root Folder.")
        except KeyError as e:
            raise ValueError(f"Configuration file is missing required key: {e}")

        # 2c. Prepare SQL and S3 path
        aws_region = flat_config.get('aws_region', 'us-east-1')
        start_str = start_time_utc.strftime('%Y-%m-%d %H:%M:%S')
        end_str = end_time_utc.strftime('%Y-%m-%d %H:%M:%S')

        if 'query_limit' in flat_config:
            limit_str = f"LIMIT {flat_config['query_limit']}"
            inner_sql = (
                f"SELECT url, "
                f"CASE "
                f"  WHEN categories IS NULL OR categories = '' OR categories = 'undefined' THEN NULL "
                f"  ELSE "
                f"    CASE "
                f"      WHEN urlc.convert_categories(categories) IS NULL THEN NULL "
                f"      ELSE urlc.convert_categories(categories) "
                f"    END "
                f"END AS cat_id, "
                f"create_date, gmt_modified, gmt_create, 'urlc_offline' AS source "
                f"FROM urlc.urlc_release WHERE gmt_modified BETWEEN '{start_str}' AND '{end_str}' "
                f"AND LENGTH(categories) > 0 AND categories != 'undefined' {limit_str}"
            )
            sql_statement = f"SELECT * FROM ({inner_sql}) WHERE cat_id IS NOT NULL"
        else:
            inner_sql = (
                f"SELECT url, "
                f"CASE "
                f"  WHEN categories IS NULL OR categories = '' OR categories = 'undefined' THEN NULL "
                f"  ELSE "
                f"    CASE "
                f"      WHEN urlc.convert_categories(categories) IS NULL THEN NULL "
                f"      ELSE urlc.convert_categories(categories) "
                f"    END "
                f"END AS cat_id, "
                f"create_date, gmt_modified, gmt_create, 'urlc_offline' AS source "
                f"FROM urlc.urlc_release "
                f"WHERE gmt_modified BETWEEN '{start_str}' AND '{end_str}' "
                f"AND LENGTH(categories) > 0 AND categories != 'undefined'"
            )
            sql_statement = f"SELECT * FROM ({inner_sql}) WHERE cat_id IS NOT NULL"

        print(f"Using query template: SELECT ... FROM urlc.urlc_release ..., with LIMIT: {flat_config.get('query_limit')}")

        dynamic_s3_export_prefix = f"{s3_root_folder}/urlc-offline_db/"

        unload_file_prefix = "urlc-offline_db_"
        s3_export_path = f"s3://{flat_config['s3_bucket_name']}/{dynamic_s3_export_prefix}{unload_file_prefix}"

        print(f"Data will be exported to S3 path: {s3_export_path}")

        # 2d. Clear existing data from S3 target folder
        print("--- Initializing S3 client for folder cleanup... ---")
        s3_client = boto3.client('s3', region_name=aws_region)
        clear_s3_folder(
            s3_client=s3_client,
            bucket_name=flat_config['s3_bucket_name'],
            prefix=s3_root_folder
        )

        # 2e. Execute Redshift UNLOAD
        rs_fetcher = RSDataFetcher(region_name=aws_region)
        rs_fetcher.export_data(
            db_name=flat_config['redshift_db_name'],
            wgroup_name=flat_config['redshift_workgroup_name'],
            sql_statement=sql_statement,
            s3_bucket=s3_export_path,
            iam_role=rs_iam_role
        )
        print("--- Redshift data export finished successfully. ---\n")

        # 3. AWS Batch Job Submission Step
        print("="*20 + " STEP 2: AWS BATCH JOB SUBMISSION " + "="*20)

        # 3a. Restructure config for data classes
        batch_keys = {"job_queue", "job_definition", "submit_region", "job_name"}
        batch_params = {k: flat_config[k] for k in batch_keys if k in flat_config}
        job_params = {k: flat_config[k] for k in EXPECTED_JOB_KEYS if k in flat_config}

        config_dict = {BATCH_SECTION: batch_params, JOB_SECTION: job_params}

        # 3c. Validate and Prepare Payload
        batch_settings = BatchSettings.from_dict(config_dict.get(BATCH_SECTION, {}))
        job_config = JobConfig.from_dict(config_dict.get(JOB_SECTION, {}))

        payload = {
            'jobName': batch_settings.job_name,
            'jobQueue': batch_settings.job_queue,
            'jobDefinition': batch_settings.job_definition,
            'containerOverrides': {'environment': job_config.as_environment_list()}
        }

        # 3d. Submit the Job
        print("\n" + "-"*15 + " Final Job Environment Variables " + "-"*15)
        final_environment = payload['containerOverrides']['environment']
        if not final_environment:
            print("    (No environment variables to be passed to the job)")
        else:
            # Sort for consistent output
            for env_var in sorted(final_environment, key=lambda x: x['name']):
                key = env_var['name']
                value = env_var['value']
                # Censor sensitive keys
                if key.lower() in SENSITIVE_KEYS:
                    print(f"    {key}: *** SENSITIVE ***")
                else:
                    print(f"    {key}: {value}")
        print("-" * (32 + len(" Final Job Environment Variables ")))

        print(f"\n>>> Initializing Boto3 client for submit region: {batch_settings.submit_region}")
        batch_client = boto3.client('batch', region_name=batch_settings.submit_region)

        print(">>> Calling submit-job API...")
        response = batch_client.submit_job(**payload)

        print("\n>>> Job submitted successfully:")
        print(f"    Job Name: {response['jobName']}")
        print(f"    Job ID: {response['jobId']}")
        print(f"    Job ARN: {response['jobArn']}")
        print(">>> Script finished successfully.")

    except (FileNotFoundError, ValueError, KeyError) as e:
        print(f"\nERROR: Configuration or execution error - {e}", file=sys.stderr)
        sys.exit(1)
    except NoCredentialsError:
        print("\nERROR: AWS credentials not found.", file=sys.stderr)
        sys.exit(1)
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        error_message = e.response.get("Error", {}).get("Message")
        print(f"\nERROR: An AWS client error occurred: {error_code} - {error_message}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nERROR: An unexpected error occurred: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
