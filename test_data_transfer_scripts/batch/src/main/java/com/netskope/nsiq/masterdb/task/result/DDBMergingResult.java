package com.netskope.nsiq.masterdb.task.result;

import com.netskope.nsiq.masterdb.model.UrlRowObject;
import java.util.List;
import java.util.Collections;

/**
 * MODIFIED: This result object now carries a list of items that failed to be written to DynamoDB.
 */
public class DDBMergingResult {
    private final String sourceId;
    private final long recordsPreparedForDdb;
    private final long recordsDoNotWriteToDdb;
    private final long ddbWriteSuccessCount;
    private final long ddbWriteFailureCount;
    private final List<UrlRowObject> failedItems;

    public DDBMergingResult(String sourceId, long recordsPreparedForDdb, long recordsDoNotWriteToDdb,
                            long ddbWriteSuccessCount, long ddbWriteFailureCount,
                            List<UrlRowObject> failedItems) {
        this.sourceId = sourceId;
        this.recordsPreparedForDdb = recordsPreparedForDdb;
        this.recordsDoNotWriteToDdb = recordsDoNotWriteToDdb;
        this.ddbWriteSuccessCount = ddbWriteSuccessCount;
        this.ddbWriteFailureCount = ddbWriteFailureCount;
        this.failedItems = (failedItems != null) ? failedItems : Collections.emptyList();
    }

    // --- Existing Getters ---
    public String getSourceId() { return sourceId; }
    public long getRecordsPreparedForDdb() { return recordsPreparedForDdb; }
    public long getRecordsDoNotWriteToDdb() { return recordsDoNotWriteToDdb; }
    public long getDdbWriteSuccessCount() { return ddbWriteSuccessCount; }
    public long getDdbWriteFailureCount() { return ddbWriteFailureCount; }

    // --- New Getter ---
    public List<UrlRowObject> getFailedItems() {
        return failedItems;
    }

    @Override
    public String toString() {
        return "DDBMergingResult{" +
                "sourceId='" + sourceId + '\'' +
                ", recordsPreparedForDdb=" + recordsPreparedForDdb +
                ", recordsDoNotWriteToDdb=" + recordsDoNotWriteToDdb +
                ", ddbWriteSuccessCount=" + ddbWriteSuccessCount +
                ", ddbWriteFailureCount=" + ddbWriteFailureCount +
                ", failedItemsCount=" + (failedItems != null ? failedItems.size() : 0) +
                '}';
    }
}