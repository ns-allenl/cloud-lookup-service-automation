#!/bin/sh
# entrypoint.sh - Exports required environment variables for UrlSqlSourcingBatchJob
# and runs the Java application. QUERY_LIMIT is optional.

echo "--- Starting Java Process ---"

# --- Execute the Java Application ---
# Use exec so the Java process replaces this shell script process (PID 1)
# Assumes the JAR file is in the current working directory (/app based on common Dockerfile practice)
# Assumes the pom.xml configured the main class in the JAR manifest
exec java -jar nsiq-urlmasterdb-merging-batch-job-1.0-SNAPSHOT.jar
