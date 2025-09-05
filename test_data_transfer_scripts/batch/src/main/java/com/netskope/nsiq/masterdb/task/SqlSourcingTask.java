package com.netskope.nsiq.masterdb.task;

import com.google.gson.Gson;
import com.netskope.nsiq.masterdb.config.DataSourceConfig;
import com.netskope.nsiq.masterdb.factory.UrlJdbcSourceFactory.PreparedQuery;
import com.netskope.nsiq.masterdb.task.result.DataSourcingResult;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.services.s3.S3Client;

import java.sql.*;
import java.util.List;
import java.util.concurrent.Callable;

public class SqlSourcingTask implements Callable<DataSourcingResult> {
    private static final Logger LOG = LoggerFactory.getLogger(SqlSourcingTask.class);

    private static final int DEFAULT_FETCH_SIZE = 10000;
    private static final String RAW_DIR = "raw";
    private static final String VALIDATED_DIR = "validated";
    private static final String MAP_FAILURE_DIR = "map_failures";
    private static final String TRANSFORM_FAILURE_DIR = "transform_failures";
    private static final String VALIDATE_FAILURE_DIR = "validate_failures";

    private final DataSourceConfig dataSourceConfig;
    private final S3Client s3Client;
    private final Gson gson;
    private final String s3BucketName;
    private final String s3GlobalBasePrefix;
    private final int s3BatchSize;

    public SqlSourcingTask(
            DataSourceConfig dataSourceConfig, S3Client s3Client, Gson gson,
            String s3BucketName, String s3GlobalBasePrefix, int s3BatchSize) {
        this.dataSourceConfig = dataSourceConfig;
        this.s3Client = s3Client;
        this.gson = gson;
        this.s3BucketName = s3BucketName;
        this.s3GlobalBasePrefix = (s3GlobalBasePrefix == null || s3GlobalBasePrefix.isEmpty() || s3GlobalBasePrefix.endsWith("/")) ?
                s3GlobalBasePrefix : s3GlobalBasePrefix + "/";
        this.s3BatchSize = s3BatchSize > 0 ? s3BatchSize : 10000;
    }

    @Override
    public DataSourcingResult call() throws Exception {
        String sourceId = dataSourceConfig.getSourceId();
        LOG.info("[{}] Starting SQL Sourcing Task...", sourceId);
        long taskStartTime = System.currentTimeMillis();

        String baseDir = String.format("%s%s/", this.s3GlobalBasePrefix, sourceId);
        PipelineProcessor processor = null;

        try (Connection conn = DriverManager.getConnection(dataSourceConfig.getJdbcUrl(), dataSourceConfig.getDbUser(), dataSourceConfig.getDbPassword())) {
            conn.setAutoCommit(false);

            S3BatchManager rawBatch = new S3BatchManager(s3Client, s3BucketName, baseDir, RAW_DIR, sourceId, s3BatchSize);
            S3BatchManager validatedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, VALIDATED_DIR), VALIDATED_DIR, sourceId, s3BatchSize);
            S3BatchManager mapFailedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, MAP_FAILURE_DIR), MAP_FAILURE_DIR, sourceId, s3BatchSize);
            S3BatchManager transformFailedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, TRANSFORM_FAILURE_DIR), TRANSFORM_FAILURE_DIR, sourceId, s3BatchSize);
            S3BatchManager validateFailedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, VALIDATE_FAILURE_DIR), VALIDATE_FAILURE_DIR, sourceId, s3BatchSize);

            processor = new PipelineProcessor(sourceId, dataSourceConfig.isUrlfSource(), gson,
                    rawBatch, validatedBatch, mapFailedBatch, transformFailedBatch, validateFailedBatch);

            processor.initializeValidator();

            PreparedQuery pq = dataSourceConfig.getPreparedQuery();
            try (PreparedStatement statement = conn.prepareStatement(pq.getSql())) {
                setParameters(statement, pq.getParameters());
                statement.setFetchSize(DEFAULT_FETCH_SIZE);

                try (ResultSet rs = statement.executeQuery()) {
                    LOG.info("[{}] Query executed.", sourceId);
                    while (rs.next() && !Thread.currentThread().isInterrupted()) {
                        processor.processRecordFromSql(rs);
                    }
                }
            }

            if (Thread.currentThread().isInterrupted()) {
                LOG.warn("[{}] Task interrupted during processing.", sourceId);
                conn.rollback();
                throw new InterruptedException("Task " + sourceId + " interrupted.");
            }

            processor.flushAllBatches();
            conn.commit();
            LOG.info("[{}] Data stream processing (Mapping -> Transforming -> Validating) is complete.", sourceId);

        } catch (Exception e) {
            LOG.error("[{}] A critical error occurred in the sourcing task. Error: {}", sourceId, e.getMessage(), e);
            throw new RuntimeException("Critical error in task " + sourceId, e);
        } finally {
            if (processor != null) {
                processor.closeValidator();
                processor.logSummary(taskStartTime);
            }
        }

        return processor.getResult();
    }

    private void setParameters(PreparedStatement pstmt, List<Object> parameters) throws SQLException {
        if (parameters == null) return;
        for (int i = 0; i < parameters.size(); i++) {
            pstmt.setObject(i + 1, parameters.get(i));
        }
    }
}