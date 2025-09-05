package com.netskope.nsiq.masterdb.factory;

import com.netskope.nsiq.masterdb.config.JobConfig;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.sql.Timestamp;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/**
 * Factory/Provider class for generating parameterized SQL queries for JDBC data sourcing.
 * Reads configuration like date ranges and query limits from JobConfig.
 */
public class UrlJdbcSourceFactory {
    private static final Logger LOG = LoggerFactory.getLogger(UrlJdbcSourceFactory.class);
    private final JobConfig config;

    public UrlJdbcSourceFactory(JobConfig config) {
        Objects.requireNonNull(config, "JobConfig cannot be null");
        this.config = config;
    }

    /**
     * Configuration class for query specifics (table name, columns, labels, timestamp col).
     */
    public static class QueryConfig {
        private final String tableName;
        private final String sourceLabel;
        private final String urlFieldName;

        public QueryConfig(String tableName, String sourceLabel, String urlFieldName) {
            this.tableName = Objects.requireNonNull(tableName, "tableName cannot be null");
            this.sourceLabel = Objects.requireNonNull(sourceLabel, "sourceLabel cannot be null");
            this.urlFieldName = urlFieldName;
        }

        public String getTableName() { return tableName; }
        public String getSourceLabel() { return sourceLabel; }
        public String getUrlFieldName() { return urlFieldName; }
    }

    /**
     * Represents a PreparedStatement-ready query with parameters.
     */
    public static class PreparedQuery {
        private final String sql;
        private final List<Object> parameters;

        public PreparedQuery(String sql, List<Object> parameters) {
            this.sql = sql;
            this.parameters = parameters;
        }
        public String getSql() { return sql; }
        public List<Object> getParameters() { return parameters; }
    }

    /**
     * Prepare query details (SQL with placeholders and parameters) for a URLF source.
     */
    public PreparedQuery prepareUrlfQuery(QueryConfig queryConfig) {
        Objects.requireNonNull(queryConfig, "QueryConfig cannot be null for URLF");
        if (queryConfig.getUrlFieldName() == null) {
            throw new IllegalArgumentException("urlFieldName must be provided in QueryConfig for URLF");
        }

        List<Object> params = new ArrayList<>();
        StringBuilder sqlBuilder = new StringBuilder();

        // Construct SELECT clause - Ensure all columns needed by UrlfRowMapper are selected
        sqlBuilder.append(String.format(
                "SELECT sha256, last_seen, category, state, is_exact_match, feed_sources, %s AS url, '%s' AS source FROM %s",
                queryConfig.getUrlFieldName(),
                queryConfig.getSourceLabel(),
                queryConfig.getTableName()
        ));
        sqlBuilder.append(" WHERE last_updated >= ? AND last_updated < ?");

        // Add date parameters
        try {
            // Use UTC when creating Timestamp from Instant for consistency
            params.add(Timestamp.from(OffsetDateTime.parse(config.getSourceDataIntervalStart()).toInstant()));
            params.add(Timestamp.from(OffsetDateTime.parse(config.getSourceDataIntervalEnd()).toInstant()));
        } catch (Exception e) {
            LOG.error("Error parsing configured date intervals for URLF: Start='{}', End='{}'",
                    config.getSourceDataIntervalStart(), config.getSourceDataIntervalEnd(), e);
            throw new IllegalArgumentException("Invalid date format in configuration for URLF query.", e);
        }

        // Add optional LIMIT
        Integer limit = parseQueryLimit();
        if (limit != null) {
            sqlBuilder.append(" LIMIT ?");
            params.add(limit);
        }

        String finalSql = sqlBuilder.toString();
        LOG.debug("Prepared URLF SQL for source|tablename '{}'|'{}' {}",
                queryConfig.getSourceLabel(), queryConfig.getTableName(), finalSql);
        LOG.debug("Parameters: {}", params);
        return new PreparedQuery(finalSql, params);
    }

    /**
     * Prepare query details (SQL with placeholders and parameters) for the URLC source.
     */
    public PreparedQuery prepareUrlcQuery(QueryConfig queryConfig) {
        List<Object> params = new ArrayList<>();
        StringBuilder sqlBuilder = new StringBuilder();

        // Construct SELECT clause for URLC - Ensure all columns needed by UrlcRowMapper are selected
        sqlBuilder.append("SELECT domain, update_time, cat_id, source_id, comments, ")
                .append("CASE WHEN is_ex_match='Y' THEN true ELSE false END AS is_exact_match, ")
                .append("'").append(queryConfig.getSourceLabel()).append("' AS source ")
                .append("FROM ").append(queryConfig.getTableName());

        // Construct WHERE clause
        sqlBuilder.append(" WHERE update_time >= ? AND update_time < ?")
                .append(" AND LENGTH(source_id) > 0 AND LENGTH(cat_id) > 0");

        // Add date parameters
        try {
            params.add(Timestamp.from(OffsetDateTime.parse(config.getSourceDataIntervalStart()).toInstant()));
            params.add(Timestamp.from(OffsetDateTime.parse(config.getSourceDataIntervalEnd()).toInstant()));
        } catch (Exception e) {
            LOG.error("Error parsing configured date intervals for URLC: Start='{}', End='{}'",
                    config.getSourceDataIntervalStart(), config.getSourceDataIntervalEnd(), e);
            throw new IllegalArgumentException("Invalid date format in configuration for URLC query.", e);
        }

        // Add optional LIMIT
        Integer limit = parseQueryLimit();
        if (limit != null) {
            sqlBuilder.append(" LIMIT ?");
            params.add(limit);
        }

        String finalSql = sqlBuilder.toString();
        LOG.debug("Prepared URLC SQL: {}", finalSql);
        LOG.debug("Parameters: {}", params);
        return new PreparedQuery(finalSql, params);
    }

    // Helper method to parse the query limit from JobConfig
    private Integer parseQueryLimit() {
        // Use the getter that returns Integer directly if available (like the one added to JobConfig)
        Integer limit = config.getQueryLimitAsInt();
        if (limit != null && limit > 0) {
            LOG.debug("Applying query limit: {}", limit);
            return limit;
        } else {
            // Warning logged by getQueryLimitAsInt if value was present but invalid/non-positive
            LOG.debug("No valid positive query limit configured or found.");
            return null;
        }
    }
}
