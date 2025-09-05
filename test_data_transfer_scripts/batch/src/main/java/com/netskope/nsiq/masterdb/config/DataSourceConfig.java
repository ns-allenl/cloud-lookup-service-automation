package com.netskope.nsiq.masterdb.config;

import com.netskope.nsiq.masterdb.factory.UrlJdbcSourceFactory.PreparedQuery;
import java.util.Objects;

public final class DataSourceConfig {
    public enum SourceType { SQL, S3 }

    private final SourceType type;
    private final String sourceId;
    private final boolean isUrlfSource;

    // SQL-specific fields
    private final String jdbcUrl;
    private final String dbUser;
    private final String dbPassword;
    private final PreparedQuery preparedQuery;

    // S3-specific fields
    private final String s3Bucket;
    private final String s3Key;

    /**
     * Constructor for SQL Data Sources.
     */
    public DataSourceConfig(
            String sourceId,
            String jdbcUrl,
            String dbUser,
            String dbPassword,
            PreparedQuery preparedQuery,
            boolean isUrlfSource) {
        this.type = SourceType.SQL;
        this.sourceId = Objects.requireNonNull(sourceId, "sourceId cannot be null");
        this.isUrlfSource = isUrlfSource;
        this.jdbcUrl = Objects.requireNonNull(jdbcUrl, "jdbcUrl cannot be null");
        this.dbUser = dbUser;
        this.dbPassword = dbPassword;
        this.preparedQuery = Objects.requireNonNull(preparedQuery, "preparedQuery cannot be null");
        this.s3Bucket = null;
        this.s3Key = null;
    }

    /**
     * Constructor for S3 Data Sources.
     */
    public DataSourceConfig(String sourceId, String s3Bucket, String s3Key, boolean isUrlfSource) {
        this.type = SourceType.S3;
        this.sourceId = Objects.requireNonNull(sourceId, "sourceId cannot be null");
        this.isUrlfSource = isUrlfSource;
        this.s3Bucket = Objects.requireNonNull(s3Bucket, "s3Bucket cannot be null");
        this.s3Key = Objects.requireNonNull(s3Key, "s3Key cannot be null");
        this.jdbcUrl = null;
        this.dbUser = null;
        this.dbPassword = null;
        this.preparedQuery = null;
    }

    // --- Getters ---

    public SourceType getType() {
        return type;
    }

    public String getSourceId() { return sourceId; }
    public boolean isUrlfSource() { return isUrlfSource; }

    // SQL getters
    public String getJdbcUrl() { return jdbcUrl; }
    public String getDbUser() { return dbUser; }
    public String getDbPassword() { return dbPassword; }
    public PreparedQuery getPreparedQuery() { return preparedQuery; }

    // S3 getters
    public String getS3Bucket() { return s3Bucket; }
    public String getS3Key() { return s3Key; }
}