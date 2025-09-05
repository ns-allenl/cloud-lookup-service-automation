#!/usr/bin/env python3

import argparse
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import sys
import os

DEFAULT_SECRET_NAME = "dev-secret-nsiq-urlmasterdbmerger-useast1"
DEFAULT_REGION      = "us-east-1"

def download_secret_to_file(secret_name: str, region_name: str, output_path: str) -> bool:
    """
    Fetches the SecretString from Secrets Manager and writes it to a local file.
    Returns True on success, False otherwise.
    """
    try:
        session = boto3.Session(region_name=region_name)
        client = session.client('secretsmanager')
        resp = client.get_secret_value(SecretId=secret_name)
        secret_string = resp.get('SecretString')
        if not secret_string:
            print(f"Error: Secret '{secret_name}' has no SecretString.")
            return False

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(secret_string)
        print(f"Secret '{secret_name}' written to '{output_path}'.")
        return True

    except NoCredentialsError:
        print("Error: AWS credentials not found. Please configure AWS credentials.")
        return False
    except ClientError as e:
        print(f"AWS ClientError: {e}")
        return False
    except Exception as e:
        print(f"Unexpected error: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Download AWS Secrets Manager SecretString to a local file."
    )
    parser.add_argument(
        "--secret-name", "-s",
        default=DEFAULT_SECRET_NAME,
        help=f"Name or ARN of the secret (default: {DEFAULT_SECRET_NAME})."
    )
    parser.add_argument(
        "--region", "-r",
        default=DEFAULT_REGION,
        help=f"AWS region (default: {DEFAULT_REGION})."
    )
    parser.add_argument(
        "--output-file", "-o",
        required=True,
        help="Local file path to write the secret string."
    )

    args = parser.parse_args()
    success = download_secret_to_file(args.secret_name, args.region, args.output_file)
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()

