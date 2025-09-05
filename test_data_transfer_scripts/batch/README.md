# nsiq-url-masterdb-aws batch - commands

Make batch commands for the nsiq-url-masterdb-aws project.

## Usage

To build image and push to ECR, use the following command:

    $ make push ENV=dev VERSION=2.0.0

You can add the specific environment and version you want to use. The default environment is `dev` and the default version is `latest`.

To run the local-testing: run redshift quering and submit to AWS Batch, use the following command:

    $ make local-run-merger-pipeline SUBMIT_JOB_CONFIG_FILE=./merger-pipeline-testing/_config.predev.json INTERVAL_HOURS=24
