package com.netskope.nsiq.masterdb.model;

import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.*;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.netskope.nsiq.masterdb.util.GsonLocalDateTimeAdapter;
import com.google.gson.annotations.Expose;

public class UrlRowObject {
    @Expose
    String urlHash;
    @Expose
    String url;
    @Expose
    Long sourceId;
    Set<Long> categoriesSet = new HashSet<>();
    @Expose
    LocalDateTime updatedAt;
    LocalDateTime expiredAt;
    @Expose
    Boolean isExactMatch = UrlConstants.DEFAULT_IS_EXACT_MATCH;
    @Expose
    Boolean isValid = UrlConstants.DEFAULT_IS_VALID;
    @Expose
    String comment;
    @Expose
    String urlfCategoryList;
    @Expose
    String urlcCategoryList;
    @Expose
    String source;

    public UrlRowObject() {}

    public String getUrlcCategoryList() {
        return urlcCategoryList;
    }

    public void setUrlcCategoryList(String urlcCategoryList) {
        this.urlcCategoryList = urlcCategoryList;
    }

    public String getUrlfCategoryList() {
        return urlfCategoryList;
    }

    public void setUrlfCategoryList(String urlfCategoryList) {
        this.urlfCategoryList = urlfCategoryList;
    }

    public String getSource() {
        return source;
    }

    public void setSource(String source) {
        this.source = source;
    }

    public Set<Long> getCategoriesSet() {
        return categoriesSet == null ? new HashSet<>() : categoriesSet;
    }

    public void setCategoriesSet(Set<Long> categoriesSet) {
        if (categoriesSet != null) {
            this.categoriesSet = new HashSet<>(categoriesSet);
        } else {
            this.categoriesSet = new HashSet<>();
        }
    }

    private void setCategoriesSetInternal(Iterable<Long> categories) {
        this.categoriesSet.clear();
        if (categories != null) {
            for (Long category : categories) {
                if (category != null) {
                    this.categoriesSet.add(category);
                }
            }
        }
    }

    public String getComment() {
        return comment;
    }

    public void setComment(String comment) {
        this.comment = comment;
    }

    public String getUrlHash() {
        return urlHash;
    }

    public void setUrlHash(String urlHash) {
        this.urlHash = urlHash;
    }

    public LocalDateTime getExpiredAt() {
        return expiredAt;
    }

    public void setExpiredAt(LocalDateTime expiredAt) {
        this.expiredAt = expiredAt;
    }

    public Boolean getExactMatch() {
        return isExactMatch;
    }

    public void setExactMatch(Boolean exactMatch) {
        isExactMatch = exactMatch;
    }

    public Boolean getValid() {
        return isValid;
    }

    public void setValid(Boolean valid) {
        isValid = valid;
    }

    public String getUrl() {
        return url;
    }

    public void setUrl(String url) {
        this.url = url;
    }

    public Long getSourceId() {
        return sourceId;
    }

    public void setSourceId(Long sourceId) {
        this.sourceId = sourceId;
    }

    public Iterable<Long> getCategories() {
        if (this.categoriesSet == null) {
            return Collections.emptyList();
        }
        ArrayList<Long> categories = new ArrayList<>(this.categoriesSet);
        Collections.sort(categories);
        return categories;
    }

    public void setCategories(Iterable<Long> categories) {
        setCategoriesSetInternal(categories);
    }

    public void appendCategories(Set<Long> newCategories) {
        if (newCategories != null) {
            if (this.categoriesSet == null) {
                this.categoriesSet = new HashSet<>();
            }
            this.categoriesSet.addAll(newCategories);
        }
    }

    public LocalDateTime getUpdatedAt() {
        return updatedAt;
    }

    public void setUpdatedAt(LocalDateTime updatedAt) {
        this.updatedAt = updatedAt;
    }

    public void setUpdatedAt(Timestamp updatedAt) {
        if (updatedAt != null) {
            this.updatedAt = updatedAt.toLocalDateTime();
        } else {
            this.updatedAt = null;
        }
    }

    @Override
    public String toString() {
        return "UrlRowObject{" +
                "urlHash='" + urlHash + '\'' +
                ", url='" + url + '\'' +
                ", sourceId=" + sourceId +
                ", categoriesSet=" + categoriesSet +
                ", updatedAt=" + updatedAt +
                ", isValid=" + isValid +
                '}';
    }
}
