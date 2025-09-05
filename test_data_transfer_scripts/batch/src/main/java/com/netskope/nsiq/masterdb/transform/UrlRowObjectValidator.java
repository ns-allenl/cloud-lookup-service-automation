package com.netskope.nsiq.masterdb.transform;

import com.netskope.nsiq.masterdb.model.UrlConstants;
import com.netskope.nsiq.masterdb.model.UrlRowObject;
import com.netskope.nsiq.url.normalizer.UrlfNormalizer;
import com.netskope.nsiq.url.normalizer.exception.UrlNormalizationException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.Closeable;
import java.io.IOException;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.Set;

/**
 * Plain Java URL row validator (Refactored from Flink RichFilterFunction).
 * Checks if a URL object meets criteria. Handles UrlfNormalizer initialization.
 * <p>
 * IMPORTANT: This class manages a UrlfNormalizer instance. If UrlfNormalizer is NOT thread-safe,
 * ensure that each thread uses its own instance of UrlRowObjectValidator, calling initialize()
 * before use and close() after use. This implementation creates one normalizer per validator instance.
 * </p>
 */
public class UrlRowObjectValidator implements Closeable {
    private static final Logger LOG = LoggerFactory.getLogger(UrlRowObjectValidator.class);

    private UrlfNormalizer normalizer;
    private boolean isInitialized = false;

    /**
     * Initializes resources, particularly the UrlfNormalizer.
     * MUST be called before the first call to isValid() in the current thread/instance context.
     * Includes an explicit check to ensure the UrlfNormalizer was created successfully.
     *
     * @throws IllegalStateException if UrlfNormalizer initialization fails (e.g., returns null).
     * @throws Exception if any other unexpected error occurs during initialization.
     */
    public void initialize() throws Exception {
        if (!isInitialized) {
            // Check if already instantiated (shouldn't happen with current usage pattern but good practice)
            if (normalizer == null) {
                LOG.debug("Creating new UrlfNormalizer instance...");
                try {
                    normalizer = createNormalizer();
                } catch (Exception e) {
                    LOG.error("Exception occurred during UrlfNormalizer creation.", e);
                    // Ensure state remains uninitialized and re-throw
                    normalizer = null;
                    isInitialized = false;
                    throw e;
                }

                if (normalizer == null) {
                    // This indicates createNormalizer() completed without error but returned null,
                    // or an error occurred and was caught above.
                    LOG.error("Failed to create/initialize UrlfNormalizer instance (instance is null). Cannot initialize validator.");
                    isInitialized = false;
                    // Throw a specific exception indicating the internal failure
                    throw new IllegalStateException("UrlfNormalizer instance could not be created or initialized (resulted in null).");
                }

                LOG.info("UrlfNormalizer initialized successfully in Validator instance [{}]", this.hashCode());
            } else {
                // This case implies initialize() was called before, normalizer exists, but isInitialized is false.
                // This state shouldn't normally be reachable if close() was called correctly.
                LOG.warn("Validator instance [{}] has existing normalizer but was not marked as initialized. Re-marking as initialized.", this.hashCode());
            }
            // Set flag only if normalizer is successfully created and not null
            isInitialized = true;
        } else {
            // Calling initialize() again on an already initialized instance. Benign.
            LOG.warn("initialize() called on an already initialized validator instance [{}].", this.hashCode());
        }
    }

    /**
     * Factory method for creating UrlfNormalizer instances. Allows overriding for tests.
     * @return A new UrlfNormalizer instance.
     */
    protected UrlfNormalizer createNormalizer() {
        return new UrlfNormalizer();
    }

    /**
     * Validates the given UrlRowObject based on URL format, categories, ID, and expiry.
     * Requires initialize() to have been called successfully beforehand.
     *
     * @param row The UrlRowObject to validate.
     * @return {@code true} if the object is valid according to the criteria, {@code false} otherwise.
     * @throws IllegalStateException if the validator (and its normalizer) was not initialized via initialize().
     */
    public boolean isValid(UrlRowObject row) {
        // Check initialization status *first*
        if (!isInitialized || normalizer == null) {
            // Log which condition failed for better debugging
            String reason = !isInitialized ? "isInitialized flag is false" : "normalizer object is null";
            LOG.error("Validator not ready before calling isValid(). Reason: {}. Call initialize() first.", reason);
            throw new IllegalStateException("UrlRowObjectValidator not initialized or normalizer is null. Call initialize() first. Reason: " + reason);
        }

        if (row == null) {
            LOG.debug("isValid() called with null UrlRowObject. Returning false.");
            return false;
        }

        // Trim comment logic
        if (row.getComment() != null && !row.getComment().isBlank()) {
            if (row.getComment().length() > UrlConstants.MAX_DB_COMMENT_LENGTH) {
                row.setComment(row.getComment().substring(0, UrlConstants.MAX_DB_COMMENT_LENGTH));
                LOG.debug("Comment trimmed for URL: {}", row.getUrl());
            }
        }

        // --- Perform individual validation checks ---
        boolean hasValidUrl = hasValidUrlFormat(row.getUrl());
        boolean hasCats = hasCategories(row.getCategoriesSet());
        boolean validedId = isValidSha256(row.getUrlHash());
        boolean alive = isAlive(row.getExpiredAt());

        // Combine results
        boolean passed = hasValidUrl && hasCats && validedId && alive;

        // Log failure reasons if validation fails
        if (!passed && LOG.isWarnEnabled()) {

            StringBuilder failureReasons = new StringBuilder();
            if (!hasValidUrl) failureReasons.append(" invalidUrlFormat");
            if (!hasCats) failureReasons.append(" missingCategories");
            if (!validedId) failureReasons.append(" missingId(Hash)");
            if (!alive) failureReasons.append(" expired, expiredAt: " + row.getExpiredAt().toString());

            LOG.debug("URL validation failed for [{}, {}]. Reasons:{}",
                    (row.getUrl() != null ? row.getUrl() : "null URL"),
                    (row.getUrlHash() != null ? row.getUrlHash() : "null Hash"),
                    failureReasons.toString().trim());
        }

        return passed;
    }

    /**
     * Checks if the URL format is valid using the UrlfNormalizer.
     */
    private boolean hasValidUrlFormat(String url) {
        if (url == null || url.isEmpty()) {
            return false;
        }
        // Ensure normalizer is available (should be due to check in isValid, but belt-and-suspenders)
        if (this.normalizer == null) {
            LOG.error("Internal error: normalizer became null unexpectedly in hasValidUrlFormat.");
            return false;
        }
        try {
            normalizer.get(url);
            return true;
        } catch (UrlNormalizationException e) {
            if (LOG.isDebugEnabled()) {
                LOG.debug("URL normalization failed for '{}': {}", url, e.getMessage());
            }
            return false;
        } catch (Exception e) {
            LOG.error("Unexpected error normalizing URL: '{}'", url, e);
            return false;
        }
    }

    /**
     * Checks if the URL is considered "alive" based on its expiration timestamp.
     * Current logic: null expiration means it IS alive (never expires).
     */
    private boolean isAlive(LocalDateTime expiredAt) {
        // If null expiredAt means "never expires" / "is alive"
        return expiredAt == null || expiredAt.isAfter(LocalDateTime.now(ZoneOffset.UTC));
    }

    /**
     * Checks if the URL has associated categories (using the primary category set).
     */
    private boolean hasCategories(Set<Long> categories) {
        return categories != null && !categories.isEmpty();
    }

    /**
     * Validates if the input string is a valid SHA-256 hash format
     * (a 64-character lowercase hexadecimal string).
     * @param urlHash The string to validate.
     * @return true if the format is correct, otherwise false.
     */
    private boolean isValidSha256(String urlHash) {
        // First, check if the id is null to avoid a NullPointerException.
        if (urlHash == null || urlHash.isEmpty()) {
            return false;
        }

        // Use a regular expression to validate the format.
        // The meaning of "^[0-9a-f]{64}$" is:
        // ^      - Asserts the start of the string.
        // [0-9a-f] - Matches any character from '0'-'9' or 'a'-'f'.
        // {64}   - Matches the preceding token exactly 64 times.
        // $      - Asserts the end of the string.
        return urlHash.matches("^[0-9a-f]{64}$");
    }

    /**
     * Closes resources used by the validator, particularly the UrlfNormalizer if needed,
     * and resets the initialization flag.
     */
    @Override
    public void close() throws IOException {
        LOG.info("Closing UrlRowObjectValidator resources for instance [{}].", this.hashCode());
        if (normalizer instanceof Closeable) {
            LOG.debug("Closing UrlfNormalizer resource.");
            try {
                ((Closeable) normalizer).close();
            } catch (IOException e) {
                LOG.error("Error closing UrlfNormalizer: {}", e.getMessage(), e);
            }
        }
        // Ensure state is reset even if normalizer wasn't Closeable or close failed
        normalizer = null;
        isInitialized = false;
        LOG.debug("UrlRowObjectValidator resources closed for instance [{}].", this.hashCode());
    }
}
