package com.netskope.nsiq.masterdb.util;

import com.netskope.nsiq.masterdb.model.UrlConstants;
import com.netskope.nsiq.masterdb.model.UrlRowObject;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.*;
import java.util.stream.Collectors;

public class DynamoDBHelper {
    private static final Logger LOG = LoggerFactory.getLogger(DynamoDBHelper.class);

    public static final String ATTR_ID = "id";
    public static final String ATTR_URL = "url";
    public static final String ATTR_CATEGORIES = "categories";
    public static final String ATTR_EPOCH_UPDATED_AT = "epoch_updated_at";
    public static final String ATTR_EPOCH_EXPIRED_AT = "epoch_expired_at";
    public static final String ATTR_EPOCH_MASTER_UPDATED_AT = "epoch_master_updated_at";
    public static final String ATTR_EPOCH_CREATED_AT = "epoch_created_at";
    public static final String ATTR_EPOCH_MASTER_CREATED_AT = "epoch_master_created_at";
    public static final String ATTR_IS_EXACT_MATCH = "is_exact_match";
    public static final String ATTR_IS_ACTIVE = "is_active";
    public static final String ATTR_SOURCE_ID_NUM = "source_id";
    public static final String ATTR_COMMENT = "comment";
    public static final String ATTR_SOURCE_STR = "source";

    public static Map<String, AttributeValue> fetchFromDynamoDB(DynamoDbClient dynamoDbClient, String ddbTableName, String urlHash, String sourceIdForLog) throws SdkException {
        if (urlHash == null || urlHash.isEmpty()) {
            LOG.warn("[{}] Attempted DDB fetch with null/empty urlHash.", sourceIdForLog);
            return Collections.emptyMap();
        }
        Map<String, AttributeValue> key = Map.of(ATTR_ID, AttributeValue.builder().s(urlHash).build());
        GetItemRequest getRequest = GetItemRequest.builder()
                .tableName(ddbTableName)
                .key(key)
                .consistentRead(true)
                .build();
        LOG.trace("[{}] Fetching item from DDB table '{}' with key: {}", sourceIdForLog, ddbTableName, urlHash);
        GetItemResponse getResponse = dynamoDbClient.getItem(getRequest);
        return getResponse.hasItem() ? getResponse.item() : Collections.emptyMap();
    }

    public static boolean isSpecialCase(UrlRowObject existingRow, UrlRowObject candidateRow) {
        if (existingRow == null || candidateRow == null || existingRow.getCategoriesSet() == null || candidateRow.getCategoriesSet() == null) {
            return false;
        }
        Set<Long> eCats = existingRow.getCategoriesSet();
        Set<Long> cCats = candidateRow.getCategoriesSet();
        long nodId = UrlConstants.UrlCategory.NOD.getId();
        long nrdId = UrlConstants.UrlCategory.NRD.getId();
        long parkedId = UrlConstants.UrlCategory.PARKED_DOMAINS.getId();
        boolean eHasNodNrd = eCats.contains(nodId) || eCats.contains(nrdId);
        boolean cHasNodNrd = cCats.contains(nodId) || cCats.contains(nrdId);
        boolean eHasParked = eCats.contains(parkedId);
        boolean cHasParked = cCats.contains(parkedId);
        return (eHasNodNrd && cHasParked) || (cHasNodNrd && eHasParked);
    }

    public static Map<String, AttributeValue> convertToDynamoDBItem(UrlRowObject finalRow, Map<String, AttributeValue> existingItem) {
        if (finalRow == null) {
            throw new IllegalArgumentException("Input UrlRowObject cannot be null for DDB conversion.");
        }
        Map<String, AttributeValue> item = new HashMap<>();
        LocalDateTime now = LocalDateTime.now(ZoneOffset.UTC);
        long nowMicroseconds = localDateTimeToMicroseconds(now);

        if (finalRow.getUrlHash() == null || finalRow.getUrlHash().isEmpty()) {
            throw new IllegalArgumentException("urlHash (DDB key '" + ATTR_ID + "') required.");
        }
        item.put(ATTR_ID, AttributeValue.builder().s(finalRow.getUrlHash()).build());

        if (finalRow.getUrl() != null) item.put(ATTR_URL, AttributeValue.builder().s(finalRow.getUrl()).build());

        Set<Long> cats = finalRow.getCategoriesSet();
        if (cats != null && !cats.isEmpty()) {
            item.put(ATTR_CATEGORIES, AttributeValue.builder().l(
                    cats.stream().filter(Objects::nonNull)
                            .sorted()
                            .map(c -> AttributeValue.builder().n(String.valueOf(c)).build())
                            .collect(Collectors.toList())
            ).build());
        } else {
            item.put(ATTR_CATEGORIES, AttributeValue.builder().l(Collections.emptyList()).build());
        }

        if (finalRow.getUpdatedAt() != null) item.put(ATTR_EPOCH_UPDATED_AT, AttributeValue.builder().n(String.valueOf(localDateTimeToMicroseconds(finalRow.getUpdatedAt()))).build());

        if (finalRow.getExpiredAt() != null) {
            item.put(ATTR_EPOCH_EXPIRED_AT, AttributeValue.builder().n(String.valueOf(localDateTimeToSeconds(finalRow.getExpiredAt()))).build());
        }

        item.put(ATTR_EPOCH_MASTER_UPDATED_AT, AttributeValue.builder().n(String.valueOf(nowMicroseconds)).build());
        item.put(ATTR_IS_EXACT_MATCH, AttributeValue.builder().bool(finalRow.getExactMatch() != null ? finalRow.getExactMatch() : UrlConstants.DEFAULT_IS_EXACT_MATCH).build());
        item.put(ATTR_IS_ACTIVE, AttributeValue.builder().bool(finalRow.getValid() != null ? finalRow.getValid() : UrlConstants.DEFAULT_IS_VALID).build());
        if (finalRow.getSourceId() != null) item.put(ATTR_SOURCE_ID_NUM, AttributeValue.builder().n(String.valueOf(finalRow.getSourceId())).build());

        if (finalRow.getComment() != null && !finalRow.getComment().isBlank()) {
            String comment = finalRow.getComment();
            if (comment.length() > UrlConstants.MAX_DB_COMMENT_LENGTH) {
                comment = comment.substring(0, UrlConstants.MAX_DB_COMMENT_LENGTH);
                LOG.warn("Comment for hash {} was truncated to {} characters.", finalRow.getUrlHash(), UrlConstants.MAX_DB_COMMENT_LENGTH);
            }
            item.put(ATTR_COMMENT, AttributeValue.builder().s(comment).build());
        }
        if (finalRow.getSource() != null) item.put(ATTR_SOURCE_STR, AttributeValue.builder().s(finalRow.getSource()).build());

        boolean isNewItem = (existingItem == null || existingItem.isEmpty());

        if (isNewItem) {
            LOG.trace("Item with hash {} is new. Setting creation timestamps.", finalRow.getUrlHash());
            item.put(ATTR_EPOCH_CREATED_AT, AttributeValue.builder().n(String.valueOf(nowMicroseconds)).build());
            item.put(ATTR_EPOCH_MASTER_CREATED_AT, AttributeValue.builder().n(String.valueOf(nowMicroseconds)).build());
        } else {
            if (existingItem.containsKey(ATTR_EPOCH_CREATED_AT)) {
                LOG.trace("Item with hash {} exists. Preserving existing ATTR_EPOCH_CREATED_AT.", finalRow.getUrlHash());
                item.put(ATTR_EPOCH_CREATED_AT, existingItem.get(ATTR_EPOCH_CREATED_AT));
            } else {
                LOG.trace("Item with hash {} exists but has no ATTR_EPOCH_CREATED_AT. It will not be added.", finalRow.getUrlHash());
            }
            if (existingItem.containsKey(ATTR_EPOCH_MASTER_CREATED_AT)) {
                LOG.trace("Item with hash {} exists. Preserving existing ATTR_EPOCH_MASTER_CREATED_AT.", finalRow.getUrlHash());
                item.put(ATTR_EPOCH_MASTER_CREATED_AT, existingItem.get(ATTR_EPOCH_MASTER_CREATED_AT));
            } else {
                LOG.trace("Item with hash {} exists but has no ATTR_EPOCH_MASTER_CREATED_AT. It will not be added.", finalRow.getUrlHash());
            }
        }
        return item;
    }

    public static UrlRowObject extractUrlRowFromItemForComparison(Map<String, AttributeValue> item) {
        if (item == null || item.isEmpty()) return null;
        UrlRowObject obj = new UrlRowObject();
        AttributeValue idAttr = item.get(ATTR_ID);
        if (idAttr != null && idAttr.s() != null) obj.setUrlHash(idAttr.s());

        AttributeValue categoriesAttr = item.get(ATTR_CATEGORIES);
        if (categoriesAttr != null && categoriesAttr.hasL()) {
            try {
                obj.setCategoriesSet(categoriesAttr.l().stream()
                        .filter(av -> av.n() != null && !av.n().isEmpty())
                        .map(av -> Long.parseLong(av.n()))
                        .collect(Collectors.toSet()));
            } catch (NumberFormatException e) {
                LOG.error("Failed to parse category number for comparison. ID: '{}'. Error: {}",
                        (obj.getUrlHash() != null ? obj.getUrlHash() : "UNKNOWN"), e.getMessage());
                obj.setCategoriesSet(new HashSet<>());
            }
        } else {
            obj.setCategoriesSet(new HashSet<>());
        }

        AttributeValue isActiveAttr = item.get(ATTR_IS_ACTIVE);
        if (isActiveAttr != null && isActiveAttr.bool() != null) {
            obj.setValid(isActiveAttr.bool());
        } else {
            obj.setValid(UrlConstants.DEFAULT_IS_VALID);
        }

        AttributeValue updatedAtAttr = item.get(ATTR_EPOCH_UPDATED_AT);
        if (updatedAtAttr != null && updatedAtAttr.n() != null && !updatedAtAttr.n().isEmpty()) {
            try {
                obj.setUpdatedAt(microsecondsToLocalDateTime(Long.parseLong(updatedAtAttr.n())));
            } catch (NumberFormatException e) {
                LOG.error("Failed to parse {} '{}' for comparison. ID: '{}'.", ATTR_EPOCH_UPDATED_AT, updatedAtAttr.n(),
                        (obj.getUrlHash() != null ? obj.getUrlHash() : "UNKNOWN"), e);
            }
        }

        AttributeValue sourceIdNumAttr = item.get(ATTR_SOURCE_ID_NUM);
        if (sourceIdNumAttr != null && sourceIdNumAttr.n() != null && !sourceIdNumAttr.n().isEmpty()) {
            try {
                obj.setSourceId(Long.parseLong(sourceIdNumAttr.n()));
            } catch (NumberFormatException e) {
                LOG.error("Failed to parse {} '{}' for comparison. ID: '{}'.", ATTR_SOURCE_ID_NUM, sourceIdNumAttr.n(),
                        (obj.getUrlHash() != null ? obj.getUrlHash() : "UNKNOWN"), e);
            }
        }
        return obj;
    }

    public static long localDateTimeToMicroseconds(LocalDateTime ldt) {
        if (ldt == null) return 0L;
        try {
            long seconds = ldt.toEpochSecond(ZoneOffset.UTC);
            long nanos = ldt.getNano();
            return Math.addExact(Math.multiplyExact(seconds, 1_000_000L), nanos / 1_000L);
        } catch (ArithmeticException e) {
            LOG.error("ArithmeticException converting LocalDateTime {} to microseconds. Overflow. Returning Long.MAX_VALUE.", ldt, e);
            return Long.MAX_VALUE;
        }
    }

    public static long localDateTimeToSeconds(LocalDateTime ldt) {
        if (ldt == null) return 0L;
        try {
            return ldt.toEpochSecond(ZoneOffset.UTC);
        } catch (ArithmeticException e) {
            LOG.error("ArithmeticException converting LocalDateTime {} to seconds. Overflow. Returning Long.MAX_VALUE.", ldt, e);
            return Long.MAX_VALUE;
        }
    }

    public static LocalDateTime microsecondsToLocalDateTime(long microseconds) {
        if (microseconds == 0L) return null;
        if (microseconds < 0L ) {
            LOG.warn("Negative microseconds value {} received for LocalDateTime conversion. Returning null.", microseconds);
            return null;
        }
        try {
            long seconds = microseconds / 1_000_000L;
            long nanoOfSecond = (microseconds % 1_000_000L) * 1_000L;
            return LocalDateTime.ofEpochSecond(seconds, (int) nanoOfSecond, ZoneOffset.UTC);
        } catch (Exception e) {
            LOG.error("Failed to convert microseconds {} to LocalDateTime. Returning null.", microseconds, e);
            return null;
        }
    }
}