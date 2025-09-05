package com.netskope.nsiq.masterdb.task.result;

import java.util.List;

/**
 * Holds the results from the SqlSourcingTask.
 */
public class DataSourcingResult {
    private final String sourceId;

    private final List<String> generatedValidatedFileS3Keys;
    private final long recordsReadFromDb;
    private final long recordsMapped;
    private final long recordsTransformed;
    private final long recordsValidated;

    public DataSourcingResult(String sourceId, List<String> generatedValidatedFileS3Keys, long recordsReadFromDb, long recordsMapped,
                              long recordsTransformed, long recordsValidated) {
        this.sourceId = sourceId;
        this.generatedValidatedFileS3Keys = generatedValidatedFileS3Keys != null ? List.copyOf(generatedValidatedFileS3Keys) : List.of();
        this.recordsReadFromDb = recordsReadFromDb;
        this.recordsMapped = recordsMapped;
        this.recordsTransformed = recordsTransformed;
        this.recordsValidated = recordsValidated;
    }

    public String getSourceId() {
        return sourceId;
    }

    public List<String> getGeneratedValidatedFileS3Keys() {
        return generatedValidatedFileS3Keys;
    }

    public long getRecordsReadFromDb() {
        return recordsReadFromDb;
    }

    public long getRecordsMapped() {
        return recordsMapped;
    }

    public long getRecordsTransformed() {
        return recordsTransformed;
    }

    public long getRecordsValidated() {
        return recordsValidated;
    }

    @Override
    public String toString() {
        return "DataSourcingResult{" +
                "sourceId='" + sourceId + '\'' +
                ", generatedValidatedFileS3Keys=" + (generatedValidatedFileS3Keys != null ? generatedValidatedFileS3Keys.size() : 0) +
                ", recordsReadFromDb=" + recordsReadFromDb +
                ", recordsMapped=" + recordsMapped +
                ", recordsTransformed=" + recordsTransformed +
                ", recordsValidated=" + recordsValidated +
                '}';
    }
}
