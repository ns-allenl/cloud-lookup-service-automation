package com.netskope.nsiq.masterdb.task;

import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;
import com.netskope.nsiq.masterdb.config.DataSourceConfig;
import com.netskope.nsiq.masterdb.task.result.DataSourcingResult;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.Callable;

public class S3SourcingTask implements Callable<DataSourcingResult> {
    private static final Logger LOG = LoggerFactory.getLogger(S3SourcingTask.class);

    private final DataSourceConfig dataSourceConfig;
    private final String logicalSourceId;
    private final S3Client s3Client;
    private final Gson gson;
    private final String s3BucketName;
    private final String s3GlobalBasePrefix;
    private final int s3BatchSize;

    private static final String RAW_DIR = "raw";
    private static final String VALIDATED_DIR = "validated";
    private static final String MAP_FAILURE_DIR = "map_failures";
    private static final String TRANSFORM_FAILURE_DIR = "transform_failures";
    private static final String VALIDATE_FAILURE_DIR = "validate_failures";

    public S3SourcingTask(DataSourceConfig dataSourceConfig, String logicalSourceId, S3Client s3Client, Gson gson, String s3BucketName, String s3GlobalBasePrefix, int s3BatchSize) {
        this.dataSourceConfig = dataSourceConfig;
        this.logicalSourceId = logicalSourceId;
        this.s3Client = s3Client;
        this.gson = gson;
        this.s3BucketName = s3BucketName;
        this.s3GlobalBasePrefix = (s3GlobalBasePrefix == null || s3GlobalBasePrefix.isEmpty() || s3GlobalBasePrefix.endsWith("/")) ?
                s3GlobalBasePrefix : s3GlobalBasePrefix + "/";
        this.s3BatchSize = s3BatchSize > 0 ? s3BatchSize : 10000;
    }

    @Override
    public DataSourcingResult call() throws Exception {
        String fileSpecificId = dataSourceConfig.getSourceId();
        String bucket = dataSourceConfig.getS3Bucket();
        String key = dataSourceConfig.getS3Key();
        LOG.info("[{}] Starting S3 Sourcing Task for single file: s3://{}/{})",
                this.logicalSourceId, bucket, key);

        long taskStartTime = System.currentTimeMillis();
        PipelineProcessor processor = null;

        try {
            String rawBaseDir = String.format("%s%s/", this.s3GlobalBasePrefix, this.logicalSourceId);

            S3BatchManager rawBatch = new S3BatchManager(s3Client, s3BucketName, rawBaseDir, RAW_DIR, fileSpecificId, s3BatchSize);
            S3BatchManager validatedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, VALIDATED_DIR), VALIDATED_DIR, fileSpecificId, s3BatchSize);
            S3BatchManager mapFailedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, MAP_FAILURE_DIR), MAP_FAILURE_DIR, fileSpecificId, s3BatchSize);
            S3BatchManager transformFailedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, TRANSFORM_FAILURE_DIR), TRANSFORM_FAILURE_DIR, fileSpecificId, s3BatchSize);
            S3BatchManager validateFailedBatch = new S3BatchManager(s3Client, s3BucketName, String.format("%s%s/", this.s3GlobalBasePrefix, VALIDATE_FAILURE_DIR), VALIDATE_FAILURE_DIR, fileSpecificId, s3BatchSize);

            processor = new PipelineProcessor(this.logicalSourceId, dataSourceConfig.isUrlfSource(), true, gson,
                    rawBatch, validatedBatch, mapFailedBatch, transformFailedBatch, validateFailedBatch);
            processor.initializeValidator();

            GetObjectRequest getReq = GetObjectRequest.builder()
                    .bucket(bucket)
                    .key(key)
                    .build();

            try (ResponseInputStream<GetObjectResponse> s3is = s3Client.getObject(getReq);
                 BufferedReader reader = new BufferedReader(new InputStreamReader(s3is, StandardCharsets.UTF_8))) {

                String line;
                while ((line = reader.readLine()) != null && !Thread.currentThread().isInterrupted()) {
                    if (line.trim().isEmpty()) continue;
                    try {
                        Map<String, Object> rawRecord = gson.fromJson(line, new TypeToken<Map<String, Object>>(){}.getType());
                        processor.processRecord(rawRecord);
                    } catch (Exception e) {
                        LOG.error("[{}] Failed to parse line or process record from S3. Line: '{}'. Error: {}", fileSpecificId, line, e.getMessage());
                    }
                }
            }

            if (Thread.currentThread().isInterrupted()) {
                LOG.warn("[{}] Task interrupted during S3 file: {} processing.", this.logicalSourceId, fileSpecificId);
                throw new InterruptedException("Source: " + this.logicalSourceId + "with S3 task " + fileSpecificId + " interrupted.");
            }

            processor.flushAllBatches();
            LOG.info("[{}] S3 file {} data stream processing complete.", this.logicalSourceId, fileSpecificId);

        } catch (Exception e) {
            LOG.error("[{}] A critical error occurred in the S3 sourcing task for file s3://{}/{}.", this.logicalSourceId, bucket, key, e);
            throw new RuntimeException("Source: " + this.logicalSourceId + ", Critical error in S3 task " + fileSpecificId, e);
        } finally {
            if (processor != null) {
                processor.closeValidator();
                processor.logSummary(taskStartTime);
            }
        }

        return processor.getResult();
    }
}