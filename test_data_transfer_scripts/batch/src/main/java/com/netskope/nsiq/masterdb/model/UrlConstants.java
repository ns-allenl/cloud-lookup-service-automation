package com.netskope.nsiq.masterdb.model;

public class UrlConstants {

    public static boolean DEFAULT_IS_VALID = true;
    public static boolean DEFAULT_IS_EXACT_MATCH = false;
    public static int MAX_DB_COMMENT_LENGTH = 1000;
    public static int SQL_DB_FETCH_SIZE = 10000;

    public enum UrlCategory {
        PARKED_DOMAINS("Parked Domains", 549),
        NRD("Newly Registered Domain", 574),
        NOD("Newly Observed Domain", 575),
        MALICIOUS_SITE("Security Risk - Compromised/malicious sites", 580);

        private final String description;
        private final Long id;

        // Constructor to initialize the attributes
        UrlCategory(String description, Integer id) {
            this.description = description;
            this.id = Long.valueOf(id);
        }

        public Long getId() {
            return id;
        }

        public String getDescription() {
            return description;
        }
    }

    public enum UrlRank {
        URLF(10L), MANUAL(20L), URLC_CLOUDSYNC(25L), URLC_OFFLINE(30L), URLC_OTHERS(35L), URLC_OEM(40L), NOD_NRD(50L);

        private Long rank;

        UrlRank(Long rank) {
            this.rank = rank;
        }

        public Long getRank() {
            return this.rank;
        }
    }

}
