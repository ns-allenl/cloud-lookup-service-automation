package com.netskope.nsiq.masterdb.transform;

import com.netskope.nsiq.masterdb.model.UrlRowObject;
import com.netskope.nsiq.masterdb.util.TypeConversionHelper;

import java.util.Map;

public class UrlcRowMapper {

    /**
     * Maps a raw record (from JSON or SQL) to a UrlRowObject for a URLC-type source.
     * @param record A map representing a single record.
     * @return A populated UrlRowObject.
     */
    public UrlRowObject mapFromRawRecord(Map<String, Object> record) {
        if (record == null) {
            throw new IllegalArgumentException("Record map cannot be null");
        }
        UrlRowObject urlc = new UrlRowObject();

        // Use the helper to try multiple keys for each field
        urlc.setUrl(TypeConversionHelper.asString(record, "domain", "url"));
        urlc.setComment(TypeConversionHelper.asString(record, "comments"));
        urlc.setUpdatedAt(TypeConversionHelper.asTimestamp(record, "update_time", "gmt_modified"));
        urlc.setUrlcCategoryList(TypeConversionHelper.asString(record, "cat_id", "urlccategorylist"));
        urlc.setExactMatch(TypeConversionHelper.asBoolean(record, "is_exact_match"));
        urlc.setSource(TypeConversionHelper.asString(record, "source"));
        urlc.setSourceId(TypeConversionHelper.asLong(record, "source_id"));

        return urlc;
    }
}