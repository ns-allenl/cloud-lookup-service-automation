package com.netskope.nsiq.masterdb.task;

import com.google.gson.Gson;
import com.netskope.nsiq.masterdb.model.UrlRowObject;
import com.netskope.nsiq.masterdb.task.result.DataSourcingResult;
import com.netskope.nsiq.masterdb.transform.UrlRowObjectTransformer;
import com.netskope.nsiq.masterdb.transform.UrlRowObjectValidator;
import com.netskope.nsiq.masterdb.transform.UrlcRowMapper;
import com.netskope.nsiq.masterdb.transform.UrlfRowMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.IOException;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class PipelineProcessor {
    private static final Logger LOG = LoggerFactory.getLogger(PipelineProcessor.class);

    private final UrlfRowMapper urlfMapper;
    private final UrlcRowMapper urlcMapper;
    private final UrlRowObjectValidator validator;
    private final Gson gson;
    private final String sourceId;
    private final boolean isUrlfSource;
    private final boolean skipRawDataWriting;
    private final S3BatchManager rawBatch;
    private final S3BatchManager validatedBatch;
    private final S3BatchManager mapFailedBatch;
    private final S3BatchManager transformFailedBatch;
    private final S3BatchManager validateFailedBatch;
    private long totalRecordsRead = 0;
    private long recordsMapped = 0;
    private long recordsTransformed = 0;
    private long recordsValidated = 0;
    private long recordsMapFailed = 0;
    private long recordsTransformFailed = 0;
    private long recordsValidateFailed = 0;
    private final List<String> generatedValidatedFileS3Keys = new ArrayList<>();

    /**
     * Default constructor for sources that write raw data.
     */
    public PipelineProcessor(String sourceId, boolean isUrlfSource, Gson gson, S3BatchManager... managers) {
        this(sourceId, isUrlfSource, false, gson, managers);
    }

    /**
     * Overloaded constructor to conditionally skip writing raw data.
     * @param sourceId The unique identifier for this processing task.
     * @param isUrlfSource True if the source is URLF-like.
     * @param skipRawDataWriting If true, the raw data writing step will be skipped.
     * @param gson Gson instance for JSON operations.
     * @param managers An array of S3BatchManager instances for various outputs.
     */
    public PipelineProcessor(String sourceId, boolean isUrlfSource, boolean skipRawDataWriting, Gson gson, S3BatchManager... managers) {
        this.sourceId = sourceId;
        this.isUrlfSource = isUrlfSource;
        this.skipRawDataWriting = skipRawDataWriting;
        this.gson = gson;
        this.rawBatch = managers[0];
        this.validatedBatch = managers[1];
        this.mapFailedBatch = managers[2];
        this.transformFailedBatch = managers[3];
        this.validateFailedBatch = managers[4];
        this.urlfMapper = new UrlfRowMapper();
        this.urlcMapper = new UrlcRowMapper();
        this.validator = new UrlRowObjectValidator();
    }

    public void initializeValidator() throws Exception {
        this.validator.initialize();
    }

    public void closeValidator() {
        try {
            this.validator.close();
        } catch (IOException e) {
            LOG.error("[{}] IOException closing UrlRowObjectValidator: {}", sourceId, e.getMessage(), e);
        }
    }

    /**
     * The NEW primary processing method that accepts a generic Map.
     * This is the common entry point for both SQL and S3 data sources.
     */
    public void processRecord(Map<String, Object> rawRecord) {
        totalRecordsRead++;
        String currentRecordIdForLog = String.format("approx record %d", totalRecordsRead);

        // 1. Raw Data (conditionally write the original record)
        if (!this.skipRawDataWriting) {
            try {
                rawBatch.add(gson.toJson(rawRecord));
            } catch (Exception e) {
                LOG.error("[{}] Error writing RAW data for {}. Skipping. Error: {}", sourceId, currentRecordIdForLog, e.getMessage());
            }
        }

        // 2. Map (from Map to UrlRowObject)
        UrlRowObject urlRowObject;
        try {
            urlRowObject = isUrlfSource ? urlfMapper.mapFromRawRecord(rawRecord) : urlcMapper.mapFromRawRecord(rawRecord);
            if (urlRowObject == null) throw new IllegalStateException("Mapper returned null object.");
            recordsMapped++;
        } catch (Exception e) {
            LOG.error("[{}] Error MAPPING {}. Writing to map_failures. Error: {}", sourceId, currentRecordIdForLog, e.getMessage(), e);
            mapFailedBatch.add(gson.toJson(rawRecord));
            recordsMapFailed++;
            return; // Stop processing this record
        }

        // 3. Transform
        try {
            UrlRowObjectTransformer.transform(urlRowObject);
            recordsTransformed++;
        } catch (Exception e) {
            LOG.error("[{}] Error TRANSFORMING {}. Writing to transform_failures. Error: {}", sourceId, currentRecordIdForLog, e.getMessage(), e);
            transformFailedBatch.add(gson.toJson(urlRowObject));
            recordsTransformFailed++;
            return; // Stop processing this record
        }

        // 4. Validate
        try {
            if (validator.isValid(urlRowObject)) {
                recordsValidated++;
                String newKey = validatedBatch.add(gson.toJson(urlRowObject));
                if (newKey != null) {
                    generatedValidatedFileS3Keys.add(newKey);
                }
            } else {
                validateFailedBatch.add(gson.toJson(urlRowObject));
                recordsValidateFailed++;
            }
        } catch (Exception e) {
            LOG.error("[{}] Error VALIDATING {}. Writing to validate_failures. Error: {}", sourceId, currentRecordIdForLog, e.getMessage(), e);
            validateFailedBatch.add(gson.toJson(urlRowObject));
            recordsValidateFailed++;
        }
    }

    /**
     * A wrapper method for processing records directly from a SQL ResultSet.
     * It converts the ResultSet row to a Map and calls the primary processRecord method.
     */
    public void processRecordFromSql(ResultSet rs) throws SQLException {
        Map<String, Object> rawRecord = resultSetRowToMapInternal(rs, rs.getMetaData());
        this.processRecord(rawRecord);
    }

    public void flushAllBatches() {
        if (!this.skipRawDataWriting) {
            rawBatch.flush();
        }
        transformFailedBatch.flush();
        mapFailedBatch.flush();
        validateFailedBatch.flush();

        String lastValidatedKey = validatedBatch.flush();
        if (lastValidatedKey != null) {
            generatedValidatedFileS3Keys.add(lastValidatedKey);
        }
    }

    public DataSourcingResult getResult() {
        return new DataSourcingResult(sourceId, generatedValidatedFileS3Keys, totalRecordsRead, recordsMapped, recordsTransformed, recordsValidated);
    }

    public void logSummary(long taskStartTime) {
        LOG.info("[{}] Summary: Read:{} | Map(Succ/Fail):{}/{} | Transform(Succ/Fail):{}/{} | Validate(Succ/Fail):{}/{} | S3 Parts(Raw/Val/Fail):{}/{}/{} | Duration:{}ms",
                sourceId,
                totalRecordsRead,
                recordsMapped, recordsMapFailed,
                recordsTransformed, recordsTransformFailed,
                recordsValidated, recordsValidateFailed,
                rawBatch.getPartCounter(), validatedBatch.getPartCounter(), validateFailedBatch.getPartCounter(),
                System.currentTimeMillis() - taskStartTime
        );
    }

    private Map<String, Object> resultSetRowToMapInternal(ResultSet rs, ResultSetMetaData metaData) throws SQLException {
        int columnCount = metaData.getColumnCount();
        Map<String, Object> rowMap = new LinkedHashMap<>(columnCount);
        for (int i = 1; i <= columnCount; i++) {
            String columnName = metaData.getColumnLabel(i);
            Object value = rs.getObject(i);
            if (value instanceof java.sql.Timestamp) {
                try { value = ((java.sql.Timestamp) value).toInstant().toString(); }
                catch (Exception e) {
                    LOG.warn("[{}] Failed to convert Timestamp for column '{}'.", sourceId, columnName);
                }
            }
            rowMap.put(columnName, value);
        }
        return rowMap;
    }
}
