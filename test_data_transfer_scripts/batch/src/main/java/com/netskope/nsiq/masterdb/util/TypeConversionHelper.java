package com.netskope.nsiq.masterdb.util;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Map; // <-- THIS LINE IS ADDED

public final class TypeConversionHelper {
    private static final Logger LOG = LoggerFactory.getLogger(TypeConversionHelper.class);

    // A collection of common timestamp formats to try parsing
    private static final DateTimeFormatter[] TIMESTAMP_FORMATTERS = new DateTimeFormatter[]{
            // For formats like "2025-07-15 22:00:13.52985"
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss.SSSSSS"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss.SSSSS"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss.SSSS"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss.SSS"),
            DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"),
            // For ISO formats like "2025-07-09T06:54:38Z"
            DateTimeFormatter.ISO_OFFSET_DATE_TIME,
            DateTimeFormatter.ISO_ZONED_DATE_TIME,
            DateTimeFormatter.ISO_LOCAL_DATE_TIME
    };

    private TypeConversionHelper() {} // Private constructor for utility class

    /**
     * Safely gets a value as a String, trying multiple alternative keys.
     * Returns the first non-null value found.
     */
    public static String asString(Map<String, Object> record, String... keys) {
        for (String key : keys) {
            Object value = record.get(key);
            if (value != null) {
                return value.toString();
            }
        }
        return null;
    }

    /**
     * Safely gets a value as a Boolean. Handles Boolean, Number (1=true), and String "true".
     */
    public static Boolean asBoolean(Map<String, Object> record, String key) {
        Object value = record.get(key);
        if (value instanceof Boolean) return (Boolean) value;
        if (value instanceof Number) return ((Number) value).intValue() == 1;
        if (value instanceof String) return "true".equalsIgnoreCase((String) value);
        return false; // Default to false if null or not a recognized format
    }

    /**
     * Safely gets a value as a Long. Handles Number and String representations.
     */
    public static Long asLong(Map<String, Object> record, String key) {
        Object value = record.get(key);
        if (value instanceof Number) return ((Number) value).longValue();
        if (value instanceof String) {
            try {
                return Long.parseLong(((String) value).trim());
            } catch (NumberFormatException e) {
                LOG.warn("Could not parse string to Long for key '{}': value='{}'", key, value);
            }
        }
        return null;
    }

    /**
     * Safely gets a value as a Timestamp, trying multiple alternative keys and parsing formats.
     */
    public static Timestamp asTimestamp(Map<String, Object> record, String... keys) {
        for (String key : keys) {
            Object value = record.get(key);
            if (value instanceof Timestamp) {
                return (Timestamp) value;
            }
            if (value instanceof String) {
                String valStr = (String) value;
                // Handle ISO 8601 with 'Z' for Zulu time
                if (valStr.endsWith("Z")) {
                    try {
                        return Timestamp.from(ZonedDateTime.parse(valStr, DateTimeFormatter.ISO_ZONED_DATE_TIME).toInstant());
                    } catch (DateTimeParseException e) {
                        // Continue to next formatters
                    }
                }
                // Handle other formats
                for (DateTimeFormatter formatter : TIMESTAMP_FORMATTERS) {
                    try {
                        return Timestamp.valueOf(LocalDateTime.parse(valStr, formatter));
                    } catch (DateTimeParseException e) {
                        // try next format
                    }
                }
                LOG.warn("Could not parse string to Timestamp using any known format for key '{}': value='{}'", key, value);
            }
        }
        return null;
    }
}