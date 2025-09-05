package com.netskope.nsiq.masterdb.transform;

import java.util.HashSet;
import java.util.Objects;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import com.netskope.nsiq.masterdb.model.UrlConstants;
import com.netskope.nsiq.masterdb.model.UrlRowObject;

public class UrlRowObjectTransformer {

    private static final Logger LOG = LoggerFactory.getLogger(UrlRowObjectTransformer.class);

    public static UrlRowObject transform(UrlRowObject obj) {
        if (Objects.equals(obj.getSource(), "urlf_urls") || Objects.equals(obj.getSource(), "urlf_domains")) {
            if (obj.getUpdatedAt() != null) obj.setExpiredAt(obj.getUpdatedAt().plusMonths(6));
            HashSet<Long> categories = processUrlfCategory(obj.getUrlfCategoryList());
            categories.add(UrlConstants.UrlCategory.MALICIOUS_SITE.getId());
            obj.appendCategories(categories);
            obj.setSourceId(UrlConstants.UrlRank.URLF.getRank());
        }

        else if (Objects.equals(obj.getSource(), "urlc_inline")) {
            obj.setUrlHash(UrlcHashEncoder.encode(obj.getUrl()));
            if (obj.getUpdatedAt() != null) obj.setExpiredAt(obj.getUpdatedAt().plusYears(50));
            obj.appendCategories(processUrlcCategory(obj.getUrlcCategoryList()));
            if (obj.getCategoriesSet().contains(UrlConstants.UrlCategory.PARKED_DOMAINS.getId())) {
                obj.setSourceId(UrlConstants.UrlRank.NOD_NRD.getRank());
            } else if (obj.getSourceId() == 1L) {
                obj.setSourceId(UrlConstants.UrlRank.MANUAL.getRank());
            } else if (obj.getSourceId() == 2L) {
                obj.setSourceId(UrlConstants.UrlRank.URLC_OFFLINE.getRank());
            } else if (obj.getSourceId() == 3L) {
                obj.setSourceId(UrlConstants.UrlRank.URLC_OEM.getRank());
            } else if (obj.getSourceId() == 4L) {
                obj.setSourceId(UrlConstants.UrlRank.URLC_OFFLINE.getRank());
            } else if (obj.getSourceId() == 6L) {
                obj.setSourceId(UrlConstants.UrlRank.URLC_CLOUDSYNC.getRank());
            } else {
                obj.setSourceId(UrlConstants.UrlRank.URLC_OTHERS.getRank());
            }
        }

        else if (Objects.equals(obj.getSource(), "nod_nrd")) {
            if (obj.getUpdatedAt() != null) obj.setExpiredAt(obj.getUpdatedAt().plusDays(30));
            obj.appendCategories(processUrlfCategory(obj.getUrlfCategoryList()));
            obj.setSourceId(UrlConstants.UrlRank.NOD_NRD.getRank());
        }

        else if (Objects.equals(obj.getSource(), "urlc_offline")) {
            obj.setUrlHash(UrlcHashEncoder.encode(obj.getUrl()));
            if (obj.getUpdatedAt() != null) obj.setExpiredAt(obj.getUpdatedAt().plusYears(50));
            obj.appendCategories(processUrlcCategory(obj.getUrlcCategoryList()));
            if (obj.getCategoriesSet().contains(UrlConstants.UrlCategory.PARKED_DOMAINS.getId())) {
                obj.setSourceId(UrlConstants.UrlRank.NOD_NRD.getRank());
            } else {
                obj.setSourceId(UrlConstants.UrlRank.URLC_OFFLINE.getRank());
            }
        }

        return obj;
    }

    private static HashSet<Long> processUrlfCategory(String urlfCategoryList) {
        // convert urlf category string to category id set
        HashSet<Long> categories = new HashSet<>();
        if (urlfCategoryList != null && !urlfCategoryList.isEmpty()) {
            for (String urlfCategoryName : UrlfCategoryDecoder.parseUrlfCategory(urlfCategoryList)) {
                Long catId = UrlfCategoryDecoder.getCategoryId(urlfCategoryName);
                if (catId > 0) {
                    categories.add(catId);
                }
            }
        }
        return categories;
    }

    private static HashSet<Long> processUrlcCategory(String urlcCategoryList) {
        // convert urlc category string to category id set
        HashSet<Long> categories = new HashSet<>();
        if (urlcCategoryList != null && !urlcCategoryList.isEmpty()) {
            for (String urlcCategoryId : urlcCategoryList.split(",")) {
                try {
                    long catId = Long.parseLong(urlcCategoryId);
                    if (catId > 0) {
                        categories.add(catId);
                    }
                } catch (NumberFormatException e) {
                    LOG.error("Error parsing URLC category ID: " + urlcCategoryId, e);
                }
            }
        }
        return categories;
    }
}
