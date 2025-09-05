package com.netskope.nsiq.masterdb.transform;

import com.netskope.nsiq.masterdb.model.UrlRowObject;
import com.netskope.nsiq.masterdb.util.TypeConversionHelper;

import java.util.Map;

public class UrlfRowMapper {

    /**
     * Maps a raw record (from a Map) to a UrlRowObject for a URLF-type source.
     * @param record A map representing a single record.
     * @return A populated UrlRowObject.
     */
    public UrlRowObject mapFromRawRecord(Map<String, Object> record) {
        if (record == null) {
            throw new IllegalArgumentException("Record map cannot be null");
        }

        UrlRowObject urlf = new UrlRowObject();

        urlf.setUrlHash(TypeConversionHelper.asString(record, "sha256"));
        urlf.setUrl(TypeConversionHelper.asString(record, "url"));
        urlf.setComment(TypeConversionHelper.asString(record, "feed_sources"));
        urlf.setUpdatedAt(TypeConversionHelper.asTimestamp(record, "last_seen"));
        urlf.setUrlfCategoryList(TypeConversionHelper.asString(record, "category"));
        urlf.setValid(TypeConversionHelper.asBoolean(record, "state"));
        urlf.setExactMatch(TypeConversionHelper.asBoolean(record, "is_exact_match"));
        urlf.setSource(TypeConversionHelper.asString(record, "source"));

        return urlf;
    }
}