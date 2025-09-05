package com.netskope.nsiq.masterdb.task;

import com.netskope.nsiq.masterdb.util.S3Helper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.services.s3.S3Client;

import java.util.ArrayList;
import java.util.List;

/**
 * Manages a batch of JSON strings and writes them to an S3 part file
 * automatically when the batch size is reached.
 */
public class S3BatchManager {
    private static final Logger LOG = LoggerFactory.getLogger(S3BatchManager.class);

    private final List<String> batch;
    private final int maxBatchSize;
    private final S3Client s3Client;
    private final String bucketName;
    private final String s3Directory;
    private final String stageName;
    private final String sourceId;
    private int partCounter = 0;

    public S3BatchManager(S3Client s3Client, String bucketName, String s3Directory, String stageName, String sourceId, int maxBatchSize) {
        this.s3Client = s3Client;
        this.bucketName = bucketName;
        this.s3Directory = s3Directory;
        this.stageName = stageName;
        this.sourceId = sourceId;
        this.maxBatchSize = maxBatchSize;
        this.batch = new ArrayList<>(maxBatchSize);
    }

    /**
     * Adds a record to the batch and writes the batch to S3 if it's full.
     */
    public String add(String jsonRecord) {
        batch.add(jsonRecord);
        if (batch.size() >= maxBatchSize) {
            return flush();
        }
        return null; // Return null if the batch was not flushed
    }

    /**
     * Writes the current batch to S3, even if it's not full.
     * @return The key of the file written, or null if nothing was written.
     */
    public String flush() {
        if (batch.isEmpty()) {
            return null;
        }

        partCounter++;
        String s3Key = String.format("%s%s_part-%05d.jsonl", s3Directory, sourceId, partCounter);
        try {
            S3Helper.writeListToS3Object(s3Client, bucketName, s3Key, batch, sourceId, stageName.toUpperCase());
            LOG.debug("[{}] Flushed {} records to S3 stage '{}' (part {}).", sourceId, batch.size(), stageName, partCounter);
        } catch (Exception e) {
            LOG.error("[{}] Failed to write batch to S3 stage '{}' (part {}). Key: s3://{}/{} Error: {}",
                    sourceId, stageName, partCounter, bucketName, s3Key, e.getMessage(), e);
        } finally {
            batch.clear();
        }
        return s3Key;
    }

    public int getPartCounter() {
        return partCounter;
    }
}
