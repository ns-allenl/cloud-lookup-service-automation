package com.netskope.nsiq.masterdb.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.regions.providers.DefaultAwsRegionProviderChain;
import software.amazon.awssdk.core.exception.SdkClientException;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/**
 * Configuration class for the URL SQL Sourcing Batch Job.
 * Encapsulates all configuration parameters in a single class.
 * Loads configuration from Environment Variables.
 */
public class JobConfig {

    private static final Logger LOG = LoggerFactory.getLogger(JobConfig.class);

    // --- Environment Variable Names ---
    private static final String AWS_REGION_ENV = "AWS_REGION";

    // URLF database configuration
    private static final String URLF_ENDPOINT_ENV = "URLF_ENDPOINT";
    private static final String URLF_PORT_ENV = "URLF_PORT";
    private static final String URLF_DB_NAME_ENV = "URLF_DB_NAME";
    private static final String URLF_DB_USER_ENV = "URLF_DB_USER";
    private static final String URLF_DB_PASSWORD_ENV = "URLF_DB_PASSWORD";

    // URLC database configuration
    private static final String URLC_ENDPOINT_ENV = "URLC_ENDPOINT";
    private static final String URLC_PORT_ENV = "URLC_PORT";
    private static final String URLC_DB_NAME_ENV = "URLC_DB_NAME";
    private static final String URLC_DB_USER_ENV = "URLC_DB_USER";
    private static final String URLC_DB_PASSWORD_ENV = "URLC_DB_PASSWORD";

    // Data filtering parameters
    private static final String SOURCE_DATA_INTERVAL_START_ENV = "SOURCE_DATA_INTERVAL_START";
    private static final String SOURCE_DATA_INTERVAL_END_ENV = "SOURCE_DATA_INTERVAL_END";
    private static final String QUERY_LIMIT_ENV = "QUERY_LIMIT"; // Optional

    // S3 Output configuration
    private static final String S3_BUCKET_NAME_ENV = "S3_BUCKET_NAME";
    private static final String S3_EXPORT_PATH_PREFIX_ENV = "S3_EXPORT_PATH_PREFIX";
    private static final String S3_BATCH_SIZE_ENV = "S3_BATCH_SIZE";

    // DynamoDB Configuration
    private static final String DDB_TABLE_NAME_ENV = "DDB_TABLE_NAME";
    private static final String DDB_BATCH_SIZE_ENV = "DDB_BATCH_SIZE";

    // Service Configuration
    private static final String SQL_DB_SOURCING_THREADS_ENV = "SQL_DB_SOURCING_THREADS";
    private static final String S3_SOURCING_THREADS_ENV = "S3_SOURCING_THREADS";
    private static final String DDB_MERGING_THREADS_ENV = "DDB_MERGING_THREADS";

    // --- Configuration Properties (Final Fields) ---
    private final Region awsRegion;

    // URLF Database Configuration
    private final String urlfJdbcUrl;
    private final String urlfDbUser;
    private final String urlfDbPassword;

    // URLC Database configuration
    private final String urlcJdbcUrl;
    private final String urlcDbUser;
    private final String urlcDbPassword;

    // Data Filtering Parameters
    private final String sourceDataIntervalStart;
    private final String sourceDataIntervalEnd;
    private final String queryLimit;

    // S3 Output Configuration
    private final String s3BucketName;
    private final String s3ExportPathPrefix;
    private final int s3BatchSize;

    // DynamoDB Configuration
    private final String ddbTableName;
    private final int ddbBatchSize;

    // Service Configuration
    private final int sqlDbSourcingThreads;
    private final int s3SourcingThreads;
    private final int ddbMergingThreads;

    /**
     * Private constructor called by the factory method.
     */
    private JobConfig(Region awsRegion,
                      String urlfJdbcUrl, String urlfDbUser, String urlfDbPassword,
                      String urlcJdbcUrl, String urlcDbUser, String urlcDbPassword,
                      String sourceDataIntervalStart, String sourceDataIntervalEnd, String queryLimit,
                      String s3BucketName, String s3ExportPathPrefix, int s3BatchSize,
                      String ddbTableName, int ddbBatchSize,
                      int sqlDbSourcingThreads, int s3SourcingThreads, int ddbMergingThreads) {
        // Use Objects.requireNonNull for mandatory fields loaded before constructor
        this.awsRegion = Objects.requireNonNull(awsRegion, "AWS Region cannot be null");
        this.s3BucketName = Objects.requireNonNull(s3BucketName, "S3 Bucket Name cannot be null");
        this.ddbTableName = Objects.requireNonNull(ddbTableName, "DynamoDB Table Name cannot be null");
        this.urlfJdbcUrl = urlfJdbcUrl;
        this.urlfDbUser = urlfDbUser;
        this.urlfDbPassword = urlfDbPassword;
        this.urlcJdbcUrl = urlcJdbcUrl;
        this.urlcDbUser = urlcDbUser;
        this.urlcDbPassword = urlcDbPassword;
        this.sourceDataIntervalStart = sourceDataIntervalStart;
        this.sourceDataIntervalEnd = sourceDataIntervalEnd;
        this.queryLimit = queryLimit;
        this.s3ExportPathPrefix = s3ExportPathPrefix;
        this.s3BatchSize = s3BatchSize;
        this.ddbBatchSize = ddbBatchSize;
        this.sqlDbSourcingThreads = sqlDbSourcingThreads;
        this.s3SourcingThreads = s3SourcingThreads;
        this.ddbMergingThreads = ddbMergingThreads;
    }

    /**
     * Loads configuration from environment variables and returns an initialized JobConfig instance.
     */
    public static JobConfig loadFromEnv() throws IllegalStateException {
        LOG.info("Loading job configuration from environment variables...");
        List<String> errors = new ArrayList<>();

        // --- AWS Region Determination ---
        Region determinedAwsRegion = resolveAwsRegion(errors);

        // --- Database Configurations ---
        String urlfEndpoint = getEnvOrDefault(URLF_ENDPOINT_ENV, "localhost", errors);
        String urlfPort = getEnvOrDefault(URLF_PORT_ENV, "5432", errors);
        String urlfDbName = getEnvOrDefault(URLF_DB_NAME_ENV, "releasedb", errors);
        String urlfDbUser = getEnvOrDefault(URLF_DB_USER_ENV, "user", errors);
        String urlfDbPassword = getEnvOrDefault(URLF_DB_PASSWORD_ENV, "password", errors);
        String resolvedUrlfJdbcUrl = String.format("jdbc:postgresql://%s:%s/%s", urlfEndpoint, urlfPort, urlfDbName);

        String urlcEndpoint = getEnvOrDefault(URLC_ENDPOINT_ENV, "localhost", errors);
        String urlcPort = getEnvOrDefault(URLC_PORT_ENV, "3306", errors);
        String urlcDbName = getEnvOrDefault(URLC_DB_NAME_ENV, "customer_access_utf8", errors);
        String urlcDbUser = getEnvOrDefault(URLC_DB_USER_ENV, "user", errors);
        String urlcDbPassword = getEnvOrDefault(URLC_DB_PASSWORD_ENV, "password", errors);
        String resolvedUrlcJdbcUrl = String.format("jdbc:mysql://%s:%s/%s?useSSL=false&allowPublicKeyRetrieval=true", urlcEndpoint, urlcPort, urlcDbName);

        // --- Data Filtering ---
        String startInterval = getEnvOrDefault(SOURCE_DATA_INTERVAL_START_ENV, "2023-01-01T00:00:00Z", errors);
        String endInterval = getEnvOrDefault(SOURCE_DATA_INTERVAL_END_ENV, "2023-12-31T23:59:59Z", errors);
        String limitQuery = System.getenv(QUERY_LIMIT_ENV);
        if (limitQuery != null && limitQuery.trim().isEmpty()) {
            limitQuery = null;
        }

        // --- S3 Output Configurations ---
        String bucketS3 = getEnvOrDefault(S3_BUCKET_NAME_ENV, null, errors);
        String prefixS3 = getEnvOrDefault(S3_EXPORT_PATH_PREFIX_ENV, "output/", errors);
        if (prefixS3 != null && !prefixS3.isEmpty() && !prefixS3.endsWith("/")) {
            prefixS3 += "/";
        }
        int batchSizeS3 = parsePositiveIntFromEnv(S3_BATCH_SIZE_ENV, System.getenv(S3_BATCH_SIZE_ENV), 10000, errors);

        // --- DynamoDB Configuration ---
        String tableNameDDB = getEnvOrDefault(DDB_TABLE_NAME_ENV, null, errors);
        int ddbBatchSize = parsePositiveIntFromEnv(DDB_BATCH_SIZE_ENV, System.getenv(DDB_BATCH_SIZE_ENV), 25, errors);

        // --- Service Configuration ---
        int sqlDbSourcingThreads = parsePositiveIntFromEnv(SQL_DB_SOURCING_THREADS_ENV, System.getenv(SQL_DB_SOURCING_THREADS_ENV), 4, errors);
        int s3SourcingThreads = parsePositiveIntFromEnv(S3_SOURCING_THREADS_ENV, System.getenv(S3_SOURCING_THREADS_ENV), 8, errors);
        int ddbMergingThreads = parsePositiveIntFromEnv(DDB_MERGING_THREADS_ENV, System.getenv(DDB_MERGING_THREADS_ENV), 8, errors);

        // --- Final Validation ---
        if (!errors.isEmpty()) {
            String errorMsg = "Configuration errors found: " + String.join("; ", errors);
            LOG.error("FATAL: Cannot start job due to configuration errors.");
            throw new IllegalStateException(errorMsg);
        }

        LOG.info("Job configuration loading complete.");
        return new JobConfig(
                determinedAwsRegion,
                resolvedUrlfJdbcUrl, urlfDbUser, urlfDbPassword,
                resolvedUrlcJdbcUrl, urlcDbUser, urlcDbPassword,
                startInterval, endInterval, limitQuery,
                bucketS3, prefixS3, batchSizeS3,
                tableNameDDB, ddbBatchSize,
                sqlDbSourcingThreads, s3SourcingThreads, ddbMergingThreads
        );
    }

    private static Region resolveAwsRegion(List<String> errors) {
        Region determinedAwsRegion = null;
        String regionSource = "unknown";
        try {
            String awsRegionEnvValue = System.getenv(AWS_REGION_ENV);
            if (awsRegionEnvValue != null && !awsRegionEnvValue.trim().isEmpty()) {
                regionSource = AWS_REGION_ENV + " environment variable";
                determinedAwsRegion = Region.of(awsRegionEnvValue.trim());
            } else {
                regionSource = "DefaultAwsRegionProviderChain";
                determinedAwsRegion = DefaultAwsRegionProviderChain.builder().build().getRegion();
            }
            LOG.info("Determined AWS Region: {} (Source: {})", determinedAwsRegion.id(), regionSource);
        } catch (Exception e) {
            String errorMsg = String.format("Could not determine AWS Region from %s. Set the %s env var. Error: %s", regionSource, AWS_REGION_ENV, e.getMessage());
            errors.add(errorMsg);
        }
        return determinedAwsRegion;
    }

    private static String getEnvOrDefault(String envVarName, String defaultValue, List<String> errors) {
        String value = System.getenv(envVarName);
        if (value == null || value.trim().isEmpty()) {
            if (defaultValue == null) {
                errors.add(String.format("Mandatory environment variable '%s' is not set or empty.", envVarName));
                return null;
            }
            return defaultValue;
        }
        return value.trim();
    }

    private static int parsePositiveIntFromEnv(String envVarName, String valueStr, int defaultValue, List<String> errors) {
        if (valueStr == null || valueStr.trim().isEmpty()) {
            return defaultValue;
        }
        try {
            int parsedValue = Integer.parseInt(valueStr.trim());
            if (parsedValue > 0) {
                return parsedValue;
            }
            LOG.warn("Invalid non-positive value '{}' for '{}', using default {}.", parsedValue, envVarName, defaultValue);
            return defaultValue;
        } catch (NumberFormatException e) {
            LOG.warn("Could not parse integer '{}' for '{}', using default {}.", valueStr, envVarName, defaultValue);
            return defaultValue;
        }
    }

    // --- Getters ---
    public Region getAwsRegion() { return awsRegion; }
    public String getUrlfJdbcUrl() { return urlfJdbcUrl; }
    public String getUrlfDbUser() { return urlfDbUser; }
    public String getUrlfDbPassword() { return urlfDbPassword; }
    public String getUrlcJdbcUrl() { return urlcJdbcUrl; }
    public String getUrlcDbUser() { return urlcDbUser; }
    public String getUrlcDbPassword() { return urlcDbPassword; }
    public String getSourceDataIntervalStart() { return sourceDataIntervalStart; }
    public String getSourceDataIntervalEnd() { return sourceDataIntervalEnd; }
    public String getQueryLimit() { return queryLimit; }
    public String getS3BucketName() { return s3BucketName; }
    public String getS3ExportPathPrefix() { return s3ExportPathPrefix; }
    public int getS3BatchSize() { return s3BatchSize; }
    public String getDdbTableName() { return ddbTableName; }
    public int getDdbBatchSize() { return ddbBatchSize; }
    public int getSqlDbSourcingThreads() { return sqlDbSourcingThreads; }
    public int getS3SourcingThreads() { return s3SourcingThreads; }
    public int getDdbMergingThreads() { return ddbMergingThreads; }

    public Integer getQueryLimitAsInt() {
        if (queryLimit == null) return null;
        try {
            int limit = Integer.parseInt(queryLimit);
            return limit > 0 ? limit : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    public void printConfig() {
        LOG.info("Job Configuration:");
        LOG.info("  AWS Region: {}", awsRegion.id());
        LOG.info("  URLF JDBC URL: {}", urlfJdbcUrl);
        LOG.info("  URLF User: {}", urlfDbUser);
        LOG.info("  URLC JDBC URL: {}", urlcJdbcUrl);
        LOG.info("  URLC User: {}", urlcDbUser);
        LOG.info("  Source Start: {}", sourceDataIntervalStart);
        LOG.info("  Source End: {}", sourceDataIntervalEnd);
        LOG.info("  S3 Bucket: {}", s3BucketName);
        LOG.info("  S3 Export Prefix: '{}'", s3ExportPathPrefix);
        LOG.info("  S3 Batch Size: {}", s3BatchSize);
        LOG.info("  DDB Table Name: {}", ddbTableName);
        LOG.info("  DDB Batch Size: {}", ddbBatchSize);
        LOG.info("  SQL DB Sourcing Threads: {}", sqlDbSourcingThreads);
        LOG.info("  S3 Sourcing Threads: {}", s3SourcingThreads);
        LOG.info("  DDB Merging Threads: {}", ddbMergingThreads);
    }
}
