package com.netskope.nsiq.masterdb.task;

import com.google.gson.Gson;
import com.netskope.nsiq.masterdb.model.UrlRowObject;
import com.netskope.nsiq.masterdb.task.result.DDBMergingResult;
import com.netskope.nsiq.masterdb.util.DynamoDBHelper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;

public class DDBMergingTask implements Callable<DDBMergingResult> {
    private static final Logger LOG = LoggerFactory.getLogger(DDBMergingTask.class);

    private static final int DYNAMODB_API_MAX_BATCH_SIZE = 100;
    private static final int MAX_RETRIES_PER_ITEM = 3;
    private static final String HASH_KEY_ATTR_NAME = "id";
    private static final String REASON_NO_WRITE_NEEDED = "NO_WRITE_NEEDED";
    private static final String REASON_NEW_ITEM = "NEW_ITEM";
    private static final String REASON_EXISTING_ITEM_UNPARSABLE = "EXISTING_ITEM_UNPARSABLE";
    private static final String REASON_UPDATE_DUE_TO_EXISTING_INVALID = "UPDATE_DUE_TO_EXISTING_INVALID";
    private static final String REASON_UPDATE_DUE_TO_SAME_SOURCE_INCOMING_NEWER = "UPDATE_DUE_TO_SAME_SOURCE_INCOMING_NEWER";
    private static final String REASON_UPDATE_DUE_TO_INCOMING_HIGHER_PRIORITY = "UPDATE_DUE_TO_INCOMING_HIGHER_PRIORITY";
    private static final String REASON_UPDATE_DUE_TO_SPECIAL_CATEGORY_MERGE = "UPDATE_DUE_TO_SPECIAL_CATEGORY_MERGE";
    private static final long[] CUSTOM_RETRY_DELAYS_MS = {0L, 1000L, 3000L, 5000L, 7000L, 9000L};
    private static final int MAX_INDIVIDUAL_ITEM_RETRIES_CONST = 5;

    private final List<UrlRowObject> recordChunk;
    private final DynamoDbClient dynamoDbClient;
    private final String ddbTableName;
    private final Gson gson;
    private final Map<String, Long> sharedDDBRecordCountsMap;
    private final int ddbBatchSize;
    private final String sourceId;
    private final int maxTotalBatchAttempts;
    private final List<UrlRowObject> failedItemsInThisTask = new ArrayList<>();

    private static class ItemToWrite {
        final UrlRowObject uroFromS3;
        TransactWriteItem transactItem;
        int retryCount = 0;
        ItemToWrite(UrlRowObject uroFromS3) { this.uroFromS3 = uroFromS3; }
        String getUrlHash() { return uroFromS3 != null ? uroFromS3.getUrlHash() : null; }
    }
    private static class WriteBatchResult {
        long doNotWriteCount = 0;
        long successCount = 0;
        long failureCount = 0;
    }
    private static class BatchCycleOutcome {
        List<ItemToWrite> itemsForNextBatchCycle = new ArrayList<>();
        List<ItemToWrite> itemsThatFailedThisBatchCycle = new ArrayList<>();
        boolean currentAttemptWasFullySuccessful = false;
        int itemsSuccessfulInThisAttempt = 0;
    }

    public DDBMergingTask(
            List<UrlRowObject> recordChunk, String sourceId,
            DynamoDbClient dynamoDbClient, String ddbTableName, Gson gson,
            Map<String, Long> sharedDDBRecordCountsMap, int ddbBatchSizeParam) {
        this.recordChunk = recordChunk;
        this.sourceId = sourceId;
        this.dynamoDbClient = dynamoDbClient;
        this.ddbTableName = ddbTableName;
        this.gson = gson;
        this.sharedDDBRecordCountsMap = sharedDDBRecordCountsMap;
        this.maxTotalBatchAttempts = MAX_RETRIES_PER_ITEM + 1;
        int requestedBatchSize = ddbBatchSizeParam > 0 ? ddbBatchSizeParam : DYNAMODB_API_MAX_BATCH_SIZE;
        this.ddbBatchSize = Math.min(requestedBatchSize, DYNAMODB_API_MAX_BATCH_SIZE);
    }

    @Override
    public DDBMergingResult call() throws Exception {
        LOG.debug("[{}] Starting DDBMergingTask for a chunk of {} records.", sourceId, recordChunk.size());
        long taskStartTime = System.currentTimeMillis();
        long recordsDoNotWriteToDdb = 0;
        long recordsPreparedForDdb = 0;
        long ddbWrittenSuccessCount = 0;

        List<ItemToWrite> itemsToBatchForDdb = new ArrayList<>(this.ddbBatchSize);

        try {
            for (UrlRowObject uroFromS3Line : recordChunk) {
                if (Thread.currentThread().isInterrupted()) {
                    LOG.warn("[{}] Task for chunk interrupted during processing.", sourceId);
                    break;
                }
                String itemHashForLog = (uroFromS3Line != null && uroFromS3Line.getUrlHash() != null) ? uroFromS3Line.getUrlHash() : "N/A";
                ItemToWrite itemToWrite = prepareItemForWrite(uroFromS3Line, itemHashForLog);
                if (itemToWrite != null) {
                    itemsToBatchForDdb.add(itemToWrite);
                    recordsPreparedForDdb++;
                } else {
                    recordsDoNotWriteToDdb++;
                }
                if (itemsToBatchForDdb.size() >= this.ddbBatchSize) {
                    WriteBatchResult result = executeTransactionBatchWithRetries(itemsToBatchForDdb);
                    recordsDoNotWriteToDdb += result.doNotWriteCount;
                    ddbWrittenSuccessCount += result.successCount;
                    itemsToBatchForDdb.clear();
                }
            }

            if (Thread.currentThread().isInterrupted()) {
                if (!itemsToBatchForDdb.isEmpty()) {
                    itemsToBatchForDdb.forEach(item -> failedItemsInThisTask.add(item.uroFromS3));
                }
                throw new InterruptedException("Task for source " + sourceId + " interrupted.");
            }

            if (!itemsToBatchForDdb.isEmpty()) {
                WriteBatchResult result = executeTransactionBatchWithRetries(itemsToBatchForDdb);
                recordsDoNotWriteToDdb += result.doNotWriteCount;
                ddbWrittenSuccessCount += result.successCount;
                itemsToBatchForDdb.clear();
            }
        } catch (InterruptedException e) {
            LOG.warn("[{}] Task for chunk was interrupted: {}", sourceId, e.getMessage());
            Thread.currentThread().interrupt();
            throw e;
        } catch (Exception e) {
            LOG.error("[{}] Critical error processing chunk for source {}: {}", sourceId, sourceId, e.getMessage(), e);
            if (!itemsToBatchForDdb.isEmpty()) {
                itemsToBatchForDdb.forEach(item -> failedItemsInThisTask.add(item.uroFromS3));
            }
            throw e;
        } finally {
            final long finalDoNotWriteCount = recordsDoNotWriteToDdb;
            final long finalDdbWritten = ddbWrittenSuccessCount;
            final long finalDdbFailed = failedItemsInThisTask.size();
            sharedDDBRecordCountsMap.compute(sourceId + "_DO_NOT_WRITE_DDB", (k, v) -> (v == null) ? finalDoNotWriteCount : v + finalDoNotWriteCount);
            sharedDDBRecordCountsMap.compute(sourceId + "_SUCCESS_DDB", (k, v) -> (v == null) ? finalDdbWritten : v + finalDdbWritten);
            if (finalDdbFailed > 0) {
                sharedDDBRecordCountsMap.compute(sourceId + "_FAILED_DDB", (k, v) -> (v == null) ? finalDdbFailed : v + finalDdbFailed);
            }
            LOG.debug("[{}] Finished DDBMergingTask for chunk. Do Not Write: {}, DDB Written Successfully: {}. DDB Failed (to be returned): {}. Duration: {}ms.",
                    sourceId, finalDoNotWriteCount, finalDdbWritten, finalDdbFailed, (System.currentTimeMillis() - taskStartTime));
        }
        return new DDBMergingResult(sourceId, recordsPreparedForDdb, recordsDoNotWriteToDdb, ddbWrittenSuccessCount, failedItemsInThisTask.size(), failedItemsInThisTask);
    }

    private ItemToWrite prepareItemForWrite(UrlRowObject incomingUro, String itemHashForLog) {
        try {
            Map<String, AttributeValue> existingDDBMap = DynamoDBHelper.fetchFromDynamoDB(dynamoDbClient, ddbTableName, incomingUro.getUrlHash(), sourceId);
            Put putOperation = buildConditionalPut(incomingUro, existingDDBMap, itemHashForLog);
            if (putOperation != null) {
                ItemToWrite itemToWriteContainer = new ItemToWrite(incomingUro);
                itemToWriteContainer.transactItem = TransactWriteItem.builder().put(putOperation).build();
                return itemToWriteContainer;
            } else {
                return null;
            }
        } catch (Exception prepError) {
            LOG.error("[{}] Error in prepareItemForWrite orchestration for item {}: {}.", sourceId, itemHashForLog, prepError.getMessage(), prepError);
            failedItemsInThisTask.add(incomingUro);
            return null;
        }
    }

    private WriteBatchResult executeTransactionBatchWithRetries(List<ItemToWrite> initialBatchItems) {
        WriteBatchResult methodScopedResult = new WriteBatchResult();
        if (initialBatchItems == null || initialBatchItems.isEmpty()) {
            return methodScopedResult;
        }
        List<ItemToWrite> currentItemsForBatchLoop = new ArrayList<>(initialBatchItems);
        List<ItemToWrite> itemsAccumulatedForSingleWrites = new ArrayList<>();
        int batchLoopAttemptCounter = 0;
        while (!currentItemsForBatchLoop.isEmpty() && batchLoopAttemptCounter < maxTotalBatchAttempts) {
            if (batchLoopAttemptCounter > 0) {
                if (!performBatchBackoff(batchLoopAttemptCounter)) {
                    itemsAccumulatedForSingleWrites.addAll(currentItemsForBatchLoop);
                    currentItemsForBatchLoop.clear();
                    break;
                }
            }
            List<ItemToWrite> itemsForThisDdbApiCall = new ArrayList<>();
            List<TransactWriteItem> sdkTransactionItemsForThisApiCall = new ArrayList<>();
            Set<String> hashesInThisApiCall = new HashSet<>();
            for (ItemToWrite item : currentItemsForBatchLoop) {
                if (item.transactItem != null && hashesInThisApiCall.add(item.getUrlHash())) {
                    itemsForThisDdbApiCall.add(item);
                    sdkTransactionItemsForThisApiCall.add(item.transactItem);
                } else {
                    LOG.warn("[{}] Duplicate or null-transaction item {} detected. Moving to single write fallback.", sourceId, item.getUrlHash());
                    itemsAccumulatedForSingleWrites.add(item);
                }
            }
            if (sdkTransactionItemsForThisApiCall.isEmpty()) {
                currentItemsForBatchLoop.clear();
                batchLoopAttemptCounter++;
                continue;
            }
            BatchCycleOutcome outcome = attemptDdbWriteCycle(itemsForThisDdbApiCall, sdkTransactionItemsForThisApiCall, batchLoopAttemptCounter + 1, methodScopedResult);
            if (outcome.currentAttemptWasFullySuccessful) {
                methodScopedResult.successCount += outcome.itemsSuccessfulInThisAttempt;
                currentItemsForBatchLoop.clear();
            } else {
                if (!outcome.itemsThatFailedThisBatchCycle.isEmpty()) {
                    itemsAccumulatedForSingleWrites.addAll(outcome.itemsThatFailedThisBatchCycle);
                }
                currentItemsForBatchLoop.clear();
                currentItemsForBatchLoop.addAll(outcome.itemsForNextBatchCycle);
            }
            batchLoopAttemptCounter++;
        }
        if (!currentItemsForBatchLoop.isEmpty()) {
            itemsAccumulatedForSingleWrites.addAll(currentItemsForBatchLoop);
        }
        if (!itemsAccumulatedForSingleWrites.isEmpty()) {
            processItemsWithSingleWrites(itemsAccumulatedForSingleWrites, methodScopedResult);
        }
        return methodScopedResult;
    }

    private void processItemsWithSingleWrites(List<ItemToWrite> itemsToProcess, WriteBatchResult overallResult) {
        if (itemsToProcess == null || itemsToProcess.isEmpty()) {
            return;
        }
        LOG.debug("[{}] Starting single-item write phase for {} items.", sourceId, itemsToProcess.size());
        for (ItemToWrite itemFromFailedBatch : itemsToProcess) {
            String itemHash = itemFromFailedBatch.getUrlHash();
            if (itemHash == null || itemHash.isEmpty()) {
                LOG.warn("[{}] Skipping item in single-write phase due to missing hash: {}", sourceId, gson.toJson(itemFromFailedBatch.uroFromS3));
                failedItemsInThisTask.add(itemFromFailedBatch.uroFromS3);
                overallResult.failureCount++;
                continue;
            }
            boolean singleItemProcessedSuccessfully = false;
            for (int attemptNum = 1; attemptNum <= MAX_INDIVIDUAL_ITEM_RETRIES_CONST + 1; attemptNum++) {
                if (Thread.currentThread().isInterrupted()) {
                    LOG.warn("[{}] Thread interrupted before single-write attempt {} for item {}.", sourceId, attemptNum, itemHash);
                    break;
                }
                if (attemptNum > 1) {
                    try {
                        long backoffTimeMs = CUSTOM_RETRY_DELAYS_MS[Math.min(attemptNum - 2, CUSTOM_RETRY_DELAYS_MS.length - 1)];
                        LOG.info("[{}] Retrying single-item write for item {}. Attempt {}/{}. Backing off for {}ms.", sourceId, itemHash, attemptNum, MAX_INDIVIDUAL_ITEM_RETRIES_CONST + 1, backoffTimeMs);
                        Thread.sleep(backoffTimeMs);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        LOG.warn("[{}] Single-item retry backoff sleep interrupted for item {}.", sourceId, itemHash, e);
                        break;
                    }
                }
                ItemToWrite freshlyPreparedItem = prepareItemForWrite(itemFromFailedBatch.uroFromS3, itemHash);
                if (freshlyPreparedItem == null || freshlyPreparedItem.transactItem == null) {
                    overallResult.doNotWriteCount++;
                    singleItemProcessedSuccessfully = true;
                    break;
                }
                try {
                    TransactWriteItemsRequest singleItemRequest = TransactWriteItemsRequest.builder().transactItems(freshlyPreparedItem.transactItem).build();
                    dynamoDbClient.transactWriteItems(singleItemRequest);
                    LOG.info("[{}] Single-item transaction SUCCEEDED for item {}.", sourceId, itemHash);
                    overallResult.successCount++;
                    singleItemProcessedSuccessfully = true;
                    break;
                } catch (Exception e) {
                    LOG.warn("[{}] Single-item transaction FAILED for item {} on attempt {}. Error: {}", sourceId, itemHash, attemptNum, e.getMessage());
                }
            }
            if (!singleItemProcessedSuccessfully) {
                LOG.error("[{}] Item {} ultimately failed all single-item write attempts. Adding to failure list.", sourceId, itemHash);
                failedItemsInThisTask.add(itemFromFailedBatch.uroFromS3);
                overallResult.failureCount++;
            }
        }
    }

    private BatchCycleOutcome attemptDdbWriteCycle(List<ItemToWrite> itemsActuallySent, List<TransactWriteItem> sdkItems, int attemptNum, WriteBatchResult result) {
        BatchCycleOutcome outcome = new BatchCycleOutcome();
        try {
            dynamoDbClient.transactWriteItems(b -> b.transactItems(sdkItems));
            outcome.currentAttemptWasFullySuccessful = true;
            outcome.itemsSuccessfulInThisAttempt = itemsActuallySent.size();
        } catch (TransactionCanceledException tce) {
            List<CancellationReason> reasons = tce.cancellationReasons();
            if (reasons == null || reasons.size() != sdkItems.size()) {
                LOG.warn("[{}] Mismatch in DDB cancellation reasons. Processing all items in batch as needing retry.", sourceId);
                itemsActuallySent.forEach(item -> handleItemProcessingAfterTce(item, "ReasonMismatch", attemptNum, outcome.itemsForNextBatchCycle, outcome.itemsThatFailedThisBatchCycle, result));
            } else {
                for (int i = 0; i < reasons.size(); i++) {
                    handleItemProcessingAfterTce(itemsActuallySent.get(i), reasons.get(i).code(), attemptNum, outcome.itemsForNextBatchCycle, outcome.itemsThatFailedThisBatchCycle, result);
                }
            }
        } catch (SdkException sdkEx) {
            LOG.error("[{}] SdkException during DDB transaction. Adding all items to failed list. Error: {}", sourceId, sdkEx.getMessage(), sdkEx);
            outcome.itemsThatFailedThisBatchCycle.addAll(itemsActuallySent);
        }
        return outcome;
    }

    private void handleItemProcessingAfterTce(ItemToWrite item, String reasonCode, int attemptNum, List<ItemToWrite> nextCycle, List<ItemToWrite> failedCycle, WriteBatchResult result) {
        item.retryCount++;
        if (item.retryCount < maxTotalBatchAttempts) {
            ItemToWrite rePrepared = prepareItemForWrite(item.uroFromS3, item.getUrlHash());
            if (rePrepared != null) {
                rePrepared.retryCount = item.retryCount;
                nextCycle.add(rePrepared);
            } else {
                result.doNotWriteCount++;
            }
        } else {
            failedCycle.add(item);
        }
    }

    private boolean performBatchBackoff(int retryNum) {
        try {
            long backoffTimeMs = CUSTOM_RETRY_DELAYS_MS[Math.min(retryNum, CUSTOM_RETRY_DELAYS_MS.length - 1)];
            LOG.info("[{}] Retrying DDB transaction batch (attempt {}). Backing off for {}ms.", sourceId, retryNum + 1, backoffTimeMs);
            Thread.sleep(backoffTimeMs);
            return true;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }

    private Put buildConditionalPut(UrlRowObject incomingUro, Map<String, AttributeValue> existingDDBItemSnapshot, String itemHashForLog) {
        String mergingWriteReason = REASON_NO_WRITE_NEEDED;
        boolean needsMerge = false;
        UrlRowObject existingUroFromDDB = null;
        boolean itemExistedInDDB = (existingDDBItemSnapshot != null && !existingDDBItemSnapshot.isEmpty());

        if (!itemExistedInDDB) {
            mergingWriteReason = REASON_NEW_ITEM;
        } else {
            existingUroFromDDB = DynamoDBHelper.extractUrlRowFromItemForComparison(existingDDBItemSnapshot);
            if (existingUroFromDDB == null) {
                mergingWriteReason = REASON_EXISTING_ITEM_UNPARSABLE;
            } else {
                Boolean existingIsValid = existingUroFromDDB.getValid();
                Long existingSourceId = existingUroFromDDB.getSourceId();
                Long incomingSourceId = incomingUro.getSourceId();
                LocalDateTime existingUpdatedAt = existingUroFromDDB.getUpdatedAt();
                LocalDateTime incomingUpdatedAt = incomingUro.getUpdatedAt();

                // Case 1: Incoming data has a higher priority source (lower sourceId value)
                if (incomingSourceId != null && (existingSourceId == null || incomingSourceId < existingSourceId)) {
                    mergingWriteReason = REASON_UPDATE_DUE_TO_INCOMING_HIGHER_PRIORITY;

                }
                // Case 2: Existing item is invalid. ONLY update if incoming is newer by timestamp.
                else if (existingIsValid != null && !existingIsValid) {
                    if (incomingUpdatedAt != null && (existingUpdatedAt == null || incomingUpdatedAt.isAfter(existingUpdatedAt))) {
                        mergingWriteReason = REASON_UPDATE_DUE_TO_EXISTING_INVALID;
                    } else {
                        mergingWriteReason = REASON_NO_WRITE_NEEDED;
                    }
                }
                // Case 3: Same source logic
                else if (Objects.equals(existingSourceId, incomingSourceId)) {
                    // Based on the clarification that NOD/NRD/Parked share the same source_id,
                    // this check is correctly placed inside the "same source" block.
                    if (DynamoDBHelper.isSpecialCase(existingUroFromDDB, incomingUro)) {
                        needsMerge = true;
                        mergingWriteReason = REASON_UPDATE_DUE_TO_SPECIAL_CATEGORY_MERGE;
                    } else if (existingUpdatedAt != null && incomingUpdatedAt != null && incomingUpdatedAt.isAfter(existingUpdatedAt)) {
                        mergingWriteReason = REASON_UPDATE_DUE_TO_SAME_SOURCE_INCOMING_NEWER;
                    }
                }
            }
        }

        LOG.info("[{}] Item {} - Merging write reason: {}. Existing item: {}. Incoming item: {}.",
                sourceId, itemHashForLog, mergingWriteReason,
                existingUroFromDDB != null ? gson.toJson(existingUroFromDDB) : "N/A",
                gson.toJson(incomingUro));

        if (REASON_NO_WRITE_NEEDED.equals(mergingWriteReason)) {
            return null;
        }

        if (needsMerge) {
            incomingUro.appendCategories(existingUroFromDDB.getCategoriesSet());
        }
        Map<String, AttributeValue> ddbItemPayload = DynamoDBHelper.convertToDynamoDBItem(incomingUro, existingDDBItemSnapshot);
        Map<String, String> expressionAttributeNames = new HashMap<>();
        expressionAttributeNames.put("#hk", HASH_KEY_ATTR_NAME);
        Map<String, AttributeValue> expressionAttributeValues = new HashMap<>();
        String conditionExpression;

        switch (mergingWriteReason) {
            case REASON_NEW_ITEM:
            case REASON_EXISTING_ITEM_UNPARSABLE:
                conditionExpression = "attribute_not_exists(#hk)";
                break;
            case REASON_UPDATE_DUE_TO_EXISTING_INVALID:
                expressionAttributeNames.put("#is_active", DynamoDBHelper.ATTR_IS_ACTIVE);
                expressionAttributeNames.put("#uat", DynamoDBHelper.ATTR_EPOCH_UPDATED_AT);
                expressionAttributeValues.put(":expected_false", AttributeValue.builder().bool(false).build());
                AttributeValue existingUatAttrFromSnapshot = existingDDBItemSnapshot.get(DynamoDBHelper.ATTR_EPOCH_UPDATED_AT);
                AttributeValue incomingUatAttrFromPayload = ddbItemPayload.get(DynamoDBHelper.ATTR_EPOCH_UPDATED_AT);
                if (existingUatAttrFromSnapshot == null || existingUatAttrFromSnapshot.n() == null) {
                    conditionExpression = "attribute_exists(#hk) AND #is_active = :expected_false AND attribute_not_exists(#uat)";
                } else {
                    expressionAttributeValues.put(":existing_uat_val", existingUatAttrFromSnapshot);
                    expressionAttributeValues.put(":incoming_uat_val", incomingUatAttrFromPayload);
                    conditionExpression = "attribute_exists(#hk) AND #is_active = :expected_false AND #uat = :existing_uat_val AND #uat < :incoming_uat_val";
                }
                break;
            case REASON_UPDATE_DUE_TO_SAME_SOURCE_INCOMING_NEWER:
                expressionAttributeNames.put("#src", DynamoDBHelper.ATTR_SOURCE_ID_NUM);
                expressionAttributeNames.put("#uat", DynamoDBHelper.ATTR_EPOCH_UPDATED_AT);
                AttributeValue expectedSourceIdAttr = existingDDBItemSnapshot.get(DynamoDBHelper.ATTR_SOURCE_ID_NUM);
                AttributeValue expectedUpdatedAtAttr = existingDDBItemSnapshot.get(DynamoDBHelper.ATTR_EPOCH_UPDATED_AT);
                if (expectedSourceIdAttr == null || expectedSourceIdAttr.n() == null) {
                    conditionExpression = "attribute_exists(#hk)";
                } else {
                    expressionAttributeValues.put(":expected_src_id", expectedSourceIdAttr);
                    if (expectedUpdatedAtAttr != null && expectedUpdatedAtAttr.n() != null) {
                        expressionAttributeValues.put(":expected_uat", expectedUpdatedAtAttr);
                        conditionExpression = "attribute_exists(#hk) AND #src = :expected_src_id AND #uat = :expected_uat";
                    } else {
                        conditionExpression = "attribute_exists(#hk) AND #src = :expected_src_id AND attribute_not_exists(#uat)";
                    }
                }
                break;
            case REASON_UPDATE_DUE_TO_SPECIAL_CATEGORY_MERGE:
                conditionExpression = "attribute_exists(#hk)";
                break;
            case REASON_UPDATE_DUE_TO_INCOMING_HIGHER_PRIORITY:
                expressionAttributeNames.put("#src", DynamoDBHelper.ATTR_SOURCE_ID_NUM);
                AttributeValue incomingPrioSourceIdAttr = ddbItemPayload.get(DynamoDBHelper.ATTR_SOURCE_ID_NUM);
                if (incomingPrioSourceIdAttr == null || incomingPrioSourceIdAttr.n() == null) {
                    conditionExpression = "attribute_exists(#hk)";
                } else {
                    expressionAttributeValues.put(":incoming_prio_val", incomingPrioSourceIdAttr);
                    conditionExpression = "attribute_exists(#hk) AND (attribute_not_exists(#src) OR #src > :incoming_prio_val)";
                }
                break;
            default:
                LOG.error("[{}] Item {} - Internal error: Unhandled mergingWriteReason: {}. Disallowing write.", sourceId, itemHashForLog, mergingWriteReason);
                return null;
        }

        Put.Builder putBuilder = Put.builder().tableName(ddbTableName).item(ddbItemPayload).conditionExpression(conditionExpression).expressionAttributeNames(expressionAttributeNames);
        if (!expressionAttributeValues.isEmpty()) {
            putBuilder.expressionAttributeValues(expressionAttributeValues);
        }
        return putBuilder.build();
    }
}