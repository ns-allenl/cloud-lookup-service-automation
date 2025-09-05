#!/usr/bin/env python3

import argparse
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import os
import sys
from typing import Union, Optional


def verify_secret_content(client: boto3.client, secret_name: str):
    """
    Fetches the secret from AWS Secrets Manager and prints its content for verification.

    Args:
        client (boto3.client): The initialized Secrets Manager client.
        secret_name (str): The name or ARN of the secret to verify.
    """
    print(f"\n--- Verifying content for secret '{secret_name}' ---")
    try:
        get_secret_value_response = client.get_secret_value(SecretId=secret_name)
        retrieved_secret_string = get_secret_value_response.get('SecretString')
        if retrieved_secret_string:
            print("Successfully retrieved secret content for verification:")
            print("----------------------------------------------------")
            print(retrieved_secret_string)
            print("----------------------------------------------------")
        elif 'SecretBinary' in get_secret_value_response:
            print("Retrieved secret is binary and not directly printable as string.")
        else:
            print("Could not retrieve SecretString for verification, but no error was raised.")
    except ClientError as e:
        print(f"Error verifying secret content for '{secret_name}': {e}")
    except Exception as e:
        print(f"An unexpected error occurred during secret verification: {e}")
    print("--- End of verification ---")


def upload_config(secret_name: str, region_name: str, config_file_path: str, description: Union[str, None] = None):
    """
    Reads an INI file and uploads its content to AWS Secrets Manager.
    If the secret exists, it updates the value. Otherwise, it creates a new secret.
    After successful creation or update, it verifies the content.

    Args:
        secret_name (str): The name or ARN of the secret.
        region_name (str): The AWS region where the secret is/will be stored.
        config_file_path (str): Path to the local INI configuration file.
        description (str, optional): Description for the secret.
    """
    print(f"Attempting to upload content from '{config_file_path}' to Secret '{secret_name}' in region '{region_name}'.")

    if not os.path.exists(config_file_path):
        print(f"Error: Configuration file not found at '{config_file_path}'")
        return False

    try:
        with open(config_file_path, 'r', encoding='utf-8') as f:
            secret_string_content = f.read()
        if not secret_string_content.strip(): # Check if content is not just whitespace
            print(f"Error: Configuration file '{config_file_path}' is empty or contains only whitespace.")
            return False
        print(f"Successfully read non-empty content from '{config_file_path}'.")
    except Exception as e:
        print(f"Error reading configuration file '{config_file_path}': {e}")
        return False

    try:
        session = boto3.Session(region_name=region_name)
        client = session.client('secretsmanager')

        operation_successful = False
        try:
            client.describe_secret(SecretId=secret_name)
            print(f"Secret '{secret_name}' found. Attempting to update its value...")
            client.put_secret_value(
                SecretId=secret_name,
                SecretString=secret_string_content
            )
            print(f"Successfully updated value for secret '{secret_name}'.")
            operation_successful = True
            if description: # If description is provided, attempt to update it for an existing secret
                 try:
                     client.update_secret(SecretId=secret_name, Description=description)
                     print(f"Updated description for secret '{secret_name}'.")
                 except ClientError as e:
                     # Log a warning if updating description fails, but don't fail the overall operation
                     print(f"Warning: Could not update description for existing secret '{secret_name}': {e}")

        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceNotFoundException':
                print(f"Secret '{secret_name}' not found. Attempting to create it...")
                create_params = {
                    'Name': secret_name,
                    'SecretString': secret_string_content
                }
                if description:
                    create_params['Description'] = description
                # KMSKeyId is no longer explicitly set here. Secrets Manager will use its default encryption.

                response = client.create_secret(**create_params)
                print(f"Successfully created secret '{secret_name}'. ARN: {response.get('ARN')}")
                operation_successful = True
            else:
                # Other ClientError
                print(f"An AWS client error occurred: {e}")
                return False # Operation failed

        if operation_successful:
            verify_secret_content(client, secret_name) # Call verification function
            return True
        else:
            return False


    except NoCredentialsError:
        print("Error: AWS credentials not found. Please configure your AWS credentials.")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Uploads an INI configuration file to AWS Secrets Manager and verifies."
    )
    parser.add_argument(
        "--secret-name",
        required=True,
        help="The name or ARN for the secret in AWS Secrets Manager (e.g., 'my-app/config/job-settings')."
    )
    parser.add_argument(
        "--region",
        required=True,
        help="The AWS region where the secret will be stored (e.g., 'us-east-1')."
    )
    parser.add_argument(
        "--config-file",
        required=True,
        help="Path to the local INI configuration file to upload."
    )
    parser.add_argument(
        "--description",
        help="Optional description for the secret."
    )
    # Removed --kms-key-id argument

    args = parser.parse_args()

    # Call upload_config without kms_key_id
    if upload_config(args.secret_name, args.region, args.config_file, args.description):
        print("\nOperation completed successfully (including verification step).")
        sys.exit(0)
    else:
        print("\nOperation failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()