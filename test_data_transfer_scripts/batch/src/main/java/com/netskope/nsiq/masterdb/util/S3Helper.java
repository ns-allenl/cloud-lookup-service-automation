package com.netskope.nsiq.masterdb.util;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Request;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Response;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.model.S3Exception;
import software.amazon.awssdk.services.s3.model.S3Object;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

public class S3Helper {
    private static final Logger LOG = LoggerFactory.getLogger(S3Helper.class);

    /**
     * Writes a list of JSON lines as a single S3 object to a specific S3 key.
     *
     * @param s3Client S3 client instance.
     * @param bucketName The S3 bucket name.
     * @param fullS3Key The complete S3 key for the object.
     * @param lines The list of JSON strings to write.
     * @param sourceIdForLog Logging identifier for the source.
     * @param stageNameForLog Logging identifier for the stage.
     * @throws S3Exception If S3 operation fails.
     */
    public static void writeListToS3Object(S3Client s3Client, String bucketName, String fullS3Key,
                                           List<String> lines, String sourceIdForLog, String stageNameForLog) throws S3Exception {
        if (lines == null || lines.isEmpty()) {
            LOG.warn("[{}] No lines to write for stage {} to S3 key s3://{}/{}", sourceIdForLog, stageNameForLog, bucketName, fullS3Key);
            return;
        }
        LOG.debug("[{}] Writing {} lines (Stage: {}) to S3: s3://{}/{}",
                sourceIdForLog, lines.size(), stageNameForLog, bucketName, fullS3Key);
        String payload = String.join("\n", lines) + "\n";

        PutObjectRequest putRequest = PutObjectRequest.builder()
                .bucket(bucketName).key(fullS3Key).contentType("application/jsonl").build();
        try {
            s3Client.putObject(putRequest, RequestBody.fromString(payload, StandardCharsets.UTF_8));
            LOG.debug("[{}] Successfully wrote {} lines (Stage: {}) to S3: s3://{}/{}",
                    sourceIdForLog, lines.size(), stageNameForLog, bucketName, fullS3Key);
        } catch (S3Exception e) {
            LOG.error("[{}] Failed to write lines (Stage: {}) to S3 key {}: {}",
                    sourceIdForLog, stageNameForLog, fullS3Key, e.getMessage(), e);
            throw e;
        }
    }

    /**
     * Lists all object keys under a given S3 prefix using manual pagination.
     * This method is a replacement for using the S3Paginator to avoid build issues.
     * It filters out any "directory" objects (i.e., keys ending with "/").
     *
     * @param s3Client S3 client instance.
     * @param bucketName The S3 bucket name.
     * @param prefix The prefix to list objects from.
     * @return A list of S3 object keys.
     */
    public static List<String> listObjectKeys(S3Client s3Client, String bucketName, String prefix) {
        LOG.info("Listing objects in bucket '{}' with prefix '{}' using manual pagination.", bucketName, prefix);
        List<String> keys = new ArrayList<>();
        String continuationToken = null;

        try {
            do {
                ListObjectsV2Request.Builder requestBuilder = ListObjectsV2Request.builder()
                        .bucket(bucketName)
                        .prefix(prefix);

                if (continuationToken != null) {
                    requestBuilder.continuationToken(continuationToken);
                }

                ListObjectsV2Response response = s3Client.listObjectsV2(requestBuilder.build());

                List<String> pageKeys = response.contents().stream()
                        .map(S3Object::key)
                        .filter(key -> !key.endsWith("/"))
                        .collect(Collectors.toList());
                keys.addAll(pageKeys);

                continuationToken = response.nextContinuationToken();

            } while (continuationToken != null);

            LOG.info("Found {} objects for prefix '{}'", keys.size(), prefix);
            return keys;

        } catch (S3Exception e) {
            LOG.error("Failed to list objects in bucket '{}' with prefix '{}': {}", bucketName, prefix, e.getMessage(), e);
            return Collections.emptyList();
        }
    }
}
