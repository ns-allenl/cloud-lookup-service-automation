package com.netskope.nsiq.masterdb;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.netskope.nsiq.masterdb.config.DataSourceConfig;
import com.netskope.nsiq.masterdb.config.JobConfig;
import com.netskope.nsiq.masterdb.factory.UrlJdbcSourceFactory;
import com.netskope.nsiq.masterdb.factory.UrlJdbcSourceFactory.QueryConfig;
import com.netskope.nsiq.masterdb.factory.UrlJdbcSourceFactory.PreparedQuery;
import com.netskope.nsiq.masterdb.model.UrlRowObject;
import com.netskope.nsiq.masterdb.task.DDBMergingTask;
import com.netskope.nsiq.masterdb.task.S3SourcingTask;
import com.netskope.nsiq.masterdb.task.SqlSourcingTask;
import com.netskope.nsiq.masterdb.task.result.DDBMergingResult;
import com.netskope.nsiq.masterdb.task.result.DataSourcingResult;
import com.netskope.nsiq.masterdb.util.GsonLocalDateTimeAdapter;
import com.netskope.nsiq.masterdb.util.S3Helper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.core.ResponseInputStream;
import software.amazon.awssdk.core.client.config.ClientOverrideConfiguration;
import software.amazon.awssdk.core.retry.RetryPolicy;
import software.amazon.awssdk.http.SdkHttpClient;
import software.amazon.awssdk.http.apache.ApacheHttpClient;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;

public class UrlSqlSourcingBatchJob {

    private static final Logger LOG = LoggerFactory.getLogger(UrlSqlSourcingBatchJob.class);
    private static final int DDB_PROCESSING_CHUNK_SIZE = 100;
    private static final String VALIDATED_DIR = "validated";
    private static final String DDB_MERGE_FAILURES_DIR = "ddb_merge_failures";
    private static final List<String> DDB_PROCESSING_PRIORITY_ORDER = Collections.unmodifiableList(
        Arrays.asList(
            // Group 1: nod / nrd
            "urlf-nrds",
            "urlf-nods",
            // Group 2: urlf norm_domains & urls
            "urlf-norm_domains",
            "urlf-norm_urls",
            // Group 3: urlc
            "urlc-inline_db",
            "urlc-offline_db"
        )
    );

    private static <T> List<List<T>> partition(List<T> list) {
        if (list == null || DDB_PROCESSING_CHUNK_SIZE <= 0) {
            return Collections.emptyList();
        }
        List<List<T>> partitions = new ArrayList<>();
        for (int i = 0; i < list.size(); i += DDB_PROCESSING_CHUNK_SIZE) {
            partitions.add(list.subList(i, Math.min(i + DDB_PROCESSING_CHUNK_SIZE, list.size())));
        }
        return partitions;
    }

    private static List<UrlRowObject> deduplicateRecordsByLatest(List<UrlRowObject> records) {
        if (records == null || records.isEmpty()) {
            return Collections.emptyList();
        }
        Map<String, UrlRowObject> uniqueRecordsMap = new HashMap<>();

        for (UrlRowObject currentRecord : records) {
            if (currentRecord == null || currentRecord.getUrlHash() == null) {
                continue;
            }
            String key = currentRecord.getUrlHash();
            UrlRowObject existingRecord = uniqueRecordsMap.get(key);

            if (existingRecord == null) {
                uniqueRecordsMap.put(key, currentRecord);
            } else {
                LocalDateTime currentTimestamp = currentRecord.getUpdatedAt();
                LocalDateTime existingTimestamp = existingRecord.getUpdatedAt();
                if (currentTimestamp != null && (existingTimestamp == null || currentTimestamp.isAfter(existingTimestamp))) {
                    uniqueRecordsMap.put(key, currentRecord);
                }
            }
        }
        return new ArrayList<>(uniqueRecordsMap.values());
    }


    public static void main(String[] args) {
        LOG.info("===== Starting URL Sourcing Batch Job (Two-Phase Architecture) =====");
        long overallJobStartTime = System.currentTimeMillis();
        boolean overallSuccess = false;
        JobConfig jobConfig = null;
        S3Client s3Client = null;
        DynamoDbClient dynamoDbClient = null;
        ExecutorService sqlSourcingExecutor = null;
        ExecutorService s3SourcingExecutor = null;
        ExecutorService phase2Executor = null;

        Map<String, Long> ddbWrittenCountsPerSource = new ConcurrentHashMap<>();
        Map<String, List<String>> validatedFilesBySource = new ConcurrentHashMap<>();
        AtomicLong totalRawDataCount = new AtomicLong(0);
        AtomicLong totalMappedDataCount = new AtomicLong(0);
        AtomicLong totalTransformedDataCount = new AtomicLong(0);
        AtomicLong totalValidatedDataCount = new AtomicLong(0);
        AtomicLong totalDoNotWriteToDdbCount = new AtomicLong(0);
        AtomicLong totalDdbWrittenSuccessCount = new AtomicLong(0);
        AtomicLong totalDdbFailedWritesCount = new AtomicLong(0);

        long phase1ExecutionTimeMs = 0;
        long phase2ExecutionTimeMs = 0;

        try {
            // SETUP: Load Job Configuration and initialize AWS clients
            LOG.info("SETUP: Loading Job Configuration...");
            jobConfig = JobConfig.loadFromEnv();
            LOG.info("SETUP: JobConfig loaded.");
            jobConfig.printConfig();
            Region awsRegion = jobConfig.getAwsRegion();
            if (awsRegion == null) throw new IllegalStateException("AWS Region configuration missing.");
            LOG.info("SETUP: Initializing AWS Clients (Region: {})...", awsRegion);
            ApacheHttpClient.Builder apacheHttpClientBuilder = ApacheHttpClient.builder();
            apacheHttpClientBuilder.maxConnections(256).socketTimeout(Duration.ofSeconds(30)).connectionTimeout(Duration.ofSeconds(5)).connectionAcquisitionTimeout(Duration.ofSeconds(10));
            SdkHttpClient sharedHttpClient = apacheHttpClientBuilder.build();
            ClientOverrideConfiguration overrideConfig = ClientOverrideConfiguration.builder().apiCallTimeout(Duration.ofSeconds(120)).apiCallAttemptTimeout(Duration.ofSeconds(10)).retryPolicy(RetryPolicy.builder().numRetries(5).build()).build();
            s3Client = S3Client.builder().httpClient(sharedHttpClient).region(awsRegion).overrideConfiguration(overrideConfig).build();
            LOG.info("SETUP: S3 Client initialized.");
            dynamoDbClient = DynamoDbClient.builder().httpClient(sharedHttpClient).region(awsRegion).overrideConfiguration(overrideConfig).build();
            LOG.info("SETUP: DynamoDB Client initialized.");
            Gson gson = new GsonBuilder().registerTypeAdapter(LocalDateTime.class, new GsonLocalDateTimeAdapter()).serializeNulls().create();
            LOG.info("SETUP: Gson instance created.");
            LOG.info("SETUP: Preparing DataSource Configurations...");
            List<DataSourceConfig> dataSourceConfigs = prepareDataSourceConfigs(jobConfig);
            if (dataSourceConfigs.isEmpty()) {
                LOG.warn("SETUP: No data sources configured. Exiting.");
                System.exit(0);
            }
            LOG.info("SETUP: {} DataSource Configurations prepared.", dataSourceConfigs.size());

            // Phase 1: Sourcing from all configured data sources
            long phase1StartTime = System.currentTimeMillis();
            LOG.info("PHASE 1: Starting data sourcing to Raw/Mapped/Transformed/Validated S3 stages.");
            sqlSourcingExecutor = Executors.newFixedThreadPool(jobConfig.getSqlDbSourcingThreads(), r -> new Thread(r, "phase1-sql-sourcing-" + r.hashCode()));
            s3SourcingExecutor = Executors.newFixedThreadPool(jobConfig.getS3SourcingThreads(), r -> new Thread(r, "phase1-s3-sourcing-" + r.hashCode()));
            List<Future<DataSourcingResult>> phase1Futures = new ArrayList<>();
            AtomicBoolean stopPipelineSignal = new AtomicBoolean(false);

            for (DataSourceConfig dsConfig : dataSourceConfigs) {
                if (dsConfig.getType() == DataSourceConfig.SourceType.SQL) {
                    LOG.info("Submitting SQL sourcing task for sourceId: {}", dsConfig.getSourceId());
                    Callable<DataSourcingResult> task = new SqlSourcingTask(dsConfig, s3Client, gson, jobConfig.getS3BucketName(), jobConfig.getS3ExportPathPrefix(), jobConfig.getS3BatchSize());
                    phase1Futures.add(sqlSourcingExecutor.submit(task));
                } else if (dsConfig.getType() == DataSourceConfig.SourceType.S3) {
                    LOG.info("Discovering files for S3 source: '{}' under prefix: s3://{}/{}",
                            dsConfig.getSourceId(), dsConfig.getS3Bucket(), dsConfig.getS3Key());

                    List<String> fileKeys = S3Helper.listObjectKeys(s3Client, dsConfig.getS3Bucket(), dsConfig.getS3Key());

                    if (fileKeys.isEmpty()) {
                        LOG.warn("No files found for S3 source: {}. Skipping.", dsConfig.getSourceId());
                        continue;
                    }

                    LOG.info("Found {} file(s) to process in parallel for source: {}", fileKeys.size(), dsConfig.getSourceId());

                    for (String fileKey : fileKeys) {

                        DataSourceConfig fileSpecificConfig = getDataSourceConfig(dsConfig, fileKey);
                        String logicalSourceId = dsConfig.getSourceId();

                        LOG.info("Submitting S3 sourcing task for specific file: s3://{}/{}", fileSpecificConfig.getS3Bucket(), fileSpecificConfig.getS3Key());
                        Callable<DataSourcingResult> task = new S3SourcingTask(fileSpecificConfig, logicalSourceId, s3Client, gson, jobConfig.getS3BucketName(), jobConfig.getS3ExportPathPrefix(), jobConfig.getS3BatchSize());
                        phase1Futures.add(s3SourcingExecutor.submit(task));
                    }
                } else {
                    LOG.warn("Unknown DataSourceConfig type for sourceId: {}. Skipping.", dsConfig.getSourceId());
                }
            }


            LOG.info("PHASE 1: Submitted {} SourcingTask instances.", phase1Futures.size());
            List<DataSourcingResult> sourcingResults = waitForTasksCompletion(phase1Futures, "SourcingTask", stopPipelineSignal);
            for (DataSourcingResult result : sourcingResults) {
                totalRawDataCount.addAndGet(result.getRecordsReadFromDb());
                totalMappedDataCount.addAndGet(result.getRecordsMapped());
                totalTransformedDataCount.addAndGet(result.getRecordsTransformed());
                totalValidatedDataCount.addAndGet(result.getRecordsValidated());
                if (result.getGeneratedValidatedFileS3Keys() != null && !result.getGeneratedValidatedFileS3Keys().isEmpty()) {
                    validatedFilesBySource.computeIfAbsent(result.getSourceId(), k -> new ArrayList<>())
                            .addAll(result.getGeneratedValidatedFileS3Keys());
                }
            }
            if (stopPipelineSignal.get()) throw new RuntimeException("Pipeline shutdown signaled due to Phase 1 task failure/interruption.");

            phase1ExecutionTimeMs = System.currentTimeMillis() - phase1StartTime;
            LOG.info("PHASE 1: Completed {} sourcing tasks. Total Read: {}, Mapped: {}, Transformed: {}, Validated: {} in {} ms.",
                    sourcingResults.size(), totalRawDataCount.get(), totalMappedDataCount.get(), totalTransformedDataCount.get(), totalValidatedDataCount.get(), phase1ExecutionTimeMs);

            shutdownExecutor(sqlSourcingExecutor, "SQL Sourcing Executor", 60);
            shutdownExecutor(s3SourcingExecutor, "S3 Sourcing Executor", 60);
            sqlSourcingExecutor = null;
            s3SourcingExecutor = null;

            // Phase 2: Sequential processing of validated files based on defined priority order
            if (!validatedFilesBySource.isEmpty()) {
                long phase2StartTime = System.currentTimeMillis();
                LOG.info("PHASE 2: Starting sequential processing of each S3 file according to defined priority.");
                phase2Executor = Executors.newFixedThreadPool(jobConfig.getDdbMergingThreads(), r -> new Thread(r, "phase2-ddb-merger-" + r.hashCode()));

                LOG.info("PHASE 2: Using DDB processing priority order defined in class: {}", DDB_PROCESSING_PRIORITY_ORDER);

                // Filter out sources that didn't actually produce validated files and preserve the order.
                List<String> actualProcessingOrder = DDB_PROCESSING_PRIORITY_ORDER.stream()
                        .filter(id -> validatedFilesBySource.containsKey(id) && !validatedFilesBySource.get(id).isEmpty())
                        .collect(Collectors.toList());

                for (String sourceId : actualProcessingOrder) {
                    List<String> filesForCurrentSource = validatedFilesBySource.get(sourceId);
                    if (filesForCurrentSource == null || filesForCurrentSource.isEmpty()) continue;
                    LOG.info("PHASE 2: Processing source '{}' (Priority Order) - has {} file(s) to process sequentially.", sourceId, filesForCurrentSource.size());

                    int fileCounter = 0;
                    for (String validatedFileKey : filesForCurrentSource) {
                        fileCounter++;
                        LOG.info("PHASE 2: Source '{}' - File ({}/{}): Starting s3://{}/{}",
                                sourceId, fileCounter, filesForCurrentSource.size(), jobConfig.getS3BucketName(), validatedFileKey);

                        List<UrlRowObject> fileSpecificFailedItems = new ArrayList<>();
                        List<Future<DDBMergingResult>> phase2FileFutures = new ArrayList<>();
                        try {
                            // Step 1: Read and parse all records from the S3 file into a list.
                            GetObjectRequest getReq = GetObjectRequest.builder().bucket(jobConfig.getS3BucketName()).key(validatedFileKey).build();
                            List<UrlRowObject> allRecordsInFile;
                            try (ResponseInputStream<GetObjectResponse> s3is = s3Client.getObject(getReq);
                                 BufferedReader reader = new BufferedReader(new InputStreamReader(s3is, StandardCharsets.UTF_8))) {
                                allRecordsInFile = reader.lines().map(line -> gson.fromJson(line, UrlRowObject.class)).filter(Objects::nonNull).collect(Collectors.toList());
                            }

                            // Step 2: De-duplicate records by latest timestamp, then partition into chunks.
                            List<UrlRowObject> deduplicatedRecords = deduplicateRecordsByLatest(allRecordsInFile);
                            List<List<UrlRowObject>> recordChunks = partition(deduplicatedRecords);
                            LOG.info("PHASE 2: Deduplication complete. Reduced {} records to {} unique records, and partitioned into {} chunks.",
                                    allRecordsInFile.size(), deduplicatedRecords.size(), recordChunks.size());

                            // Step 3: Submit each chunk as a parallel DDB merging task.
                            for (List<UrlRowObject> chunk : recordChunks) {
                                if (chunk.isEmpty()) continue;
                                phase2FileFutures.add(phase2Executor.submit(new DDBMergingTask(chunk, sourceId, dynamoDbClient, jobConfig.getDdbTableName(), gson, ddbWrittenCountsPerSource, jobConfig.getDdbBatchSize())));
                            }

                            // Step 4: Wait for all tasks for the current file to complete and collect the results.
                            String taskType = String.format("DDBMergingTask for file '%s'", validatedFileKey);
                            List<DDBMergingResult> ddbMergingResults = waitForTasksCompletion(phase2FileFutures, taskType, stopPipelineSignal);
                            for (DDBMergingResult result : ddbMergingResults) {
                                totalDoNotWriteToDdbCount.addAndGet(result.getRecordsDoNotWriteToDdb());
                                totalDdbWrittenSuccessCount.addAndGet(result.getDdbWriteSuccessCount());
                                totalDdbFailedWritesCount.addAndGet(result.getDdbWriteFailureCount());
                                if (result.getFailedItems() != null && !result.getFailedItems().isEmpty()) {
                                    fileSpecificFailedItems.addAll(result.getFailedItems());
                                }
                            }

                            // Step 5: If any failures occurred, write them to a corresponding failure file in S3.
                            if (!fileSpecificFailedItems.isEmpty()) {
                                LOG.warn("PHASE 2: {} items failed from file {}. Writing them to a dedicated failure file.", fileSpecificFailedItems.size(), validatedFileKey);
                                String failureS3Key = validatedFileKey.replace("/"+ VALIDATED_DIR + "/", "/" + DDB_MERGE_FAILURES_DIR + "/");
                                writeFailedItemsToS3(fileSpecificFailedItems, failureS3Key, s3Client, jobConfig, gson);
                            }
                            LOG.info("PHASE 2: Completed {} DDBMergingTask instances for file {}. Records Not Written: {}, DDB Success: {}, DDB Failed: {}.",
                                    ddbMergingResults.size(), totalDoNotWriteToDdbCount.get(), totalDdbWrittenSuccessCount.get(), totalDdbFailedWritesCount.get());

                        } catch (Exception e) {
                            LOG.error("PHASE 2: A critical error occurred while processing file {}. Skipping.", validatedFileKey, e);
                        }
                        if (stopPipelineSignal.get()) {
                            LOG.warn("PHASE 2: Stop signal detected. Stopping further processing for source '{}'.", sourceId);
                            break;
                        }
                    }
                    if (stopPipelineSignal.get()) {
                        throw new RuntimeException("Pipeline shutdown signaled during Phase 2 processing of source: " + sourceId);
                    }
                }

                phase2ExecutionTimeMs = System.currentTimeMillis() - phase2StartTime;
                LOG.info("PHASE 2: All sources processed sequentially. Phase 2 completed in {} ms.", phase2ExecutionTimeMs);

                shutdownExecutor(phase2Executor, "Phase 2 Executor", 90);
                phase2Executor = null;
            } else {
                LOG.warn("PHASE 1: No validated files were generated. Skipping Phase 2.");
            }
            overallSuccess = true;
        } catch (Exception e) {
            LOG.error("FATAL ERROR in UrlSourcingBatchJob: {}", e.getMessage(), e);
        } finally {
            if (sqlSourcingExecutor != null && !sqlSourcingExecutor.isShutdown()) {
                shutdownExecutor(sqlSourcingExecutor, "SQL Sourcing Executor (Finally)", 30);
            }
            if (s3SourcingExecutor != null && !s3SourcingExecutor.isShutdown()) {
                shutdownExecutor(s3SourcingExecutor, "S3 Sourcing Executor (Finally)", 30);
            }
            if (phase2Executor != null && !phase2Executor.isShutdown()) {
                shutdownExecutor(phase2Executor, "Phase 2 Executor (Finally)", 90);
            }
            if (dynamoDbClient != null) try { dynamoDbClient.close(); LOG.info("DynamoDB Client closed."); } catch (Exception ex) { LOG.warn("Error closing DDB client: {}", ex.getMessage()); }
            if (s3Client != null) try { s3Client.close(); LOG.info("S3 Client closed."); } catch (Exception ex) { LOG.warn("Error closing S3 client: {}", ex.getMessage()); }

            LOG.info("-------------------- JOB SUMMARY --------------------");
            LOG.info("S3 Bucket:                        {}", jobConfig != null ? jobConfig.getS3BucketName() : "N/A");
            LOG.info("S3 Base Prefix:                   {}", jobConfig != null ? jobConfig.getS3ExportPathPrefix() : "N/A");
            LOG.info("DynamoDB Table:                 {}", jobConfig != null ? jobConfig.getDdbTableName() : "N/A");
            LOG.info("--- Thread Counts ---");
            LOG.info("  Phase 1 (SQL Sourcing):         {}", jobConfig != null ? jobConfig.getSqlDbSourcingThreads() : "N/A");
            LOG.info("  Phase 1 (S3 Sourcing):          {}", jobConfig != null ? jobConfig.getS3SourcingThreads() : "N/A");
            LOG.info("  Phase 2 (DDB Merging):          {}", jobConfig != null ? jobConfig.getDdbMergingThreads() : "N/A");
            LOG.info("--- Global Record Counts ---");
            LOG.info("  Total Records Read (Raw):         {}", totalRawDataCount.get());
            LOG.info("  Total Records Mapped:             {}", totalMappedDataCount.get());
            LOG.info("  Total Records Transformed:        {}", totalTransformedDataCount.get());
            LOG.info("  Total Records Validated:          {}", totalValidatedDataCount.get());
            LOG.info("--- DynamoDB Write Results (Aggregated) ---");
            LOG.info("  Total Records NOT Written to DDB: {}", totalDoNotWriteToDdbCount.get());
            LOG.info("  Total DDB Written Successfully:   {}", totalDdbWrittenSuccessCount.get());
            LOG.info("  Total DDB Writes Failed:          {}", totalDdbFailedWritesCount.get());
            LOG.info("--- Execution Times ---");
            LOG.info("  Phase 1 (Data Sourcing):          {} ms", phase1ExecutionTimeMs);
            LOG.info("  Phase 2 (DDB Merging):            {} ms", phase2ExecutionTimeMs);
            LOG.info("-----------------------------------------------------");
            LOG.info("Final Job Status: {}", overallSuccess ? "SUCCESS" : "FAILED");
            LOG.info("Total Job Execution Time: {} ms", (System.currentTimeMillis() - overallJobStartTime));
            LOG.info("==================== JOB END ====================");
            System.exit(overallSuccess ? 0 : 1);
        }
    }

    private static DataSourceConfig getDataSourceConfig(DataSourceConfig dsConfig, String fileKey) {
        String originalFileName = Path.of(fileKey).getFileName().toString();
        int lastDotIndex = originalFileName.lastIndexOf('.');
        String fileSpecificSourceId;
        if (lastDotIndex > 0) {
            fileSpecificSourceId = originalFileName.substring(0, lastDotIndex);
        } else {
            fileSpecificSourceId = originalFileName;
        }

        return new DataSourceConfig(
                fileSpecificSourceId,
                dsConfig.getS3Bucket(),
                fileKey,
                dsConfig.isUrlfSource()
        );
    }

    private static void writeFailedItemsToS3(List<UrlRowObject> failedItems, String failureS3Key, S3Client s3Client, JobConfig jobConfig, Gson gson) {
        if (failedItems == null || failedItems.isEmpty() || s3Client == null || jobConfig == null) {
            return;
        }
        try {
            List<String> failedJsonLines = failedItems.stream().map(gson::toJson).collect(Collectors.toList());
            LOG.info("Writing {} failed items to S3: s3://{}/{}", failedJsonLines.size(), jobConfig.getS3BucketName(), failureS3Key);
            S3Helper.writeListToS3Object(s3Client, jobConfig.getS3BucketName(), failureS3Key, failedJsonLines, "per-file-failures", DDB_MERGE_FAILURES_DIR.toUpperCase());
        } catch (Exception e) {
            LOG.error("CRITICAL: Could not write the failure log to S3 path s3://{}/{}. {} items were lost.",
                    jobConfig.getS3BucketName(), failureS3Key, failedItems.size(), e);
        }
    }

    private static List<DataSourceConfig> prepareDataSourceConfigs(JobConfig jobConfig) {
        List<DataSourceConfig> configs = new ArrayList<>();

        // --- 1. Add existing SQL Data Sources ---
        UrlJdbcSourceFactory queryFactory = new UrlJdbcSourceFactory(jobConfig);
        Map<String, QueryConfig> urlfQueryConfigs = defineUrlfQueryConfigsFromJob(jobConfig);
        for (Map.Entry<String, QueryConfig> entry : urlfQueryConfigs.entrySet()) {
            String sourceId = entry.getKey();
            QueryConfig queryConfig = entry.getValue();
            try {
                PreparedQuery pq = queryFactory.prepareUrlfQuery(queryConfig);
                configs.add(new DataSourceConfig(sourceId, jobConfig.getUrlfJdbcUrl(), jobConfig.getUrlfDbUser(), jobConfig.getUrlfDbPassword(), pq, true));
            } catch (Exception e) {
                LOG.error("CRITICAL: Failed preparing query for URLF sourceId: {}. Halting.", sourceId, e);
                throw new RuntimeException("Query preparation failed for URLF source: " + sourceId, e);
            }
        }
        try {
            QueryConfig urlcQueryDef = new QueryConfig("inline_db", "urlc_inline", "domain");
            PreparedQuery urlcPreparedQuery = queryFactory.prepareUrlcQuery(urlcQueryDef);
            configs.add(new DataSourceConfig("urlc-inline_db", jobConfig.getUrlcJdbcUrl(), jobConfig.getUrlcDbUser(), jobConfig.getUrlcDbPassword(), urlcPreparedQuery, false));
        } catch (Exception e) {
            LOG.error("CRITICAL: Failed preparing query for URLC source. Halting.", e);
            throw new RuntimeException("Query preparation failed for URLC source", e);
        }

        // --- 2. Add new S3 Data Source ---
        String s3SourceKey = jobConfig.getS3ExportPathPrefix();
        if (s3SourceKey != null && !s3SourceKey.isBlank()) {
            String base = s3SourceKey.endsWith("/") ? s3SourceKey : s3SourceKey + "/";
            String fullS3Key = base + "urlc-offline_db/";
            LOG.info("Adding S3 data source config: s3://{}/{}", jobConfig.getS3BucketName(), fullS3Key);
            configs.add(new DataSourceConfig("urlc-offline_db", jobConfig.getS3BucketName(), fullS3Key, false));
        } else {
            LOG.warn("S3_EXPORT_PATH_PREFIX environment variable not set. Skipping S3 data source.");
        }

        return configs;
    }

    private static Map<String, QueryConfig> defineUrlfQueryConfigsFromJob(JobConfig config) {
        return Map.of(
                "urlf-nrds", new QueryConfig("n_nrds_v4", "nod_nrd", "hostname"),
                "urlf-nods", new QueryConfig("n_nods_v4", "nod_nrd", "hostname"),
                "urlf-norm_domains", new QueryConfig("normalized_domains_v4", "urlf_domains", "hostname"),
                "urlf-norm_urls", new QueryConfig("normalized_urls_v4", "urlf_urls", "url")
        );
    }

    private static <T> List<T> waitForTasksCompletion(List<Future<T>> futures, String taskType, AtomicBoolean stopFlag) {
        int completedSuccessfully = 0;
        int failedOrCancelled = 0;
        int total = futures.size();
        boolean stageInterrupted = false;
        List<T> successfulResults = new ArrayList<>();
        for (int i = 0; i < total; i++) {
            Future<T> future = futures.get(i);
            try {
                if (stopFlag.get() && !stageInterrupted) {
                    LOG.warn("[{}] Stop signal active. Attempting to cancel remaining tasks ({} left)...", taskType, total - i);
                    for (int j = i; j < total; j++) {
                        if (!futures.get(j).isDone()) futures.get(j).cancel(true);
                    }
                    stageInterrupted = true;
                }
                if (stageInterrupted && !future.isDone()) {
                    failedOrCancelled++;
                    continue;
                }
                T taskResult = future.get();
                if (future.isCancelled()) {
                    LOG.warn("[{}] Task {}/{} was CANCELLED (checked after get).", taskType, (i + 1), total);
                    failedOrCancelled++;
                    continue;
                }
                successfulResults.add(taskResult);
                completedSuccessfully++;
            } catch (ExecutionException e) {
                LOG.error("[{}] Task {}/{} FAILED!", taskType, (i + 1), total, e.getCause());
                failedOrCancelled++;
                stopFlag.set(true);
            } catch (InterruptedException | CancellationException e) {
                LOG.warn("[{}] Task {}/{} was INTERRUPTED or CANCELLED!", taskType, (i + 1), total);
                failedOrCancelled++;
                stopFlag.set(true);
                Thread.currentThread().interrupt();
            }
        }
        if (stopFlag.get()) {
            LOG.warn("[{}] Stop signal was active, ensuring all remaining tasks are cancelled.", taskType);
            for (Future<?> f : futures) {
                if (!f.isDone()) f.cancel(true);
            }
        }
        if (failedOrCancelled > 0) {
            LOG.warn("[{}] Task stage finished. Success: {}, Failed/Cancelled: {}.", taskType, completedSuccessfully, failedOrCancelled);
        }
        return successfulResults;
    }

    private static void shutdownExecutor(ExecutorService executor, String name, int timeoutSeconds) {
        if (executor == null || executor.isShutdown()) return;
        LOG.info("Shutting down executor: {}...", name);
        executor.shutdown();
        try {
            if (!executor.awaitTermination(timeoutSeconds, TimeUnit.SECONDS)) {
                LOG.warn("Executor '{}' did not terminate gracefully. Forcing shutdown...", name);
                List<Runnable> dropped = executor.shutdownNow();
                LOG.warn("Executor '{}' forced. {} tasks were dropped.", name, dropped.size());
                if (!executor.awaitTermination(timeoutSeconds / 2, TimeUnit.SECONDS)) {
                    LOG.error("Executor '{}' failed to terminate even after force.", name);
                }
            }
        } catch (InterruptedException e) {
            LOG.warn("Shutdown of '{}' was interrupted. Forcing now.", name);
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
        LOG.info("Executor '{}' shutdown complete.", name);
    }
}
