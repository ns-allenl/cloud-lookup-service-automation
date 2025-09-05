package com.netskope.nsiq.masterdb.transform;

import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;

public class UrlfCategoryDecoder {
    private static final Map<String, Long> CATEGORY_TO_ID_MAP = new HashMap<>();

    static {
        CATEGORY_TO_ID_MAP.put("NRD", 574L);
        CATEGORY_TO_ID_MAP.put("NOD", 575L);
        CATEGORY_TO_ID_MAP.put("Bot", 578L);
        CATEGORY_TO_ID_MAP.put("C&C Server", 579L);
        CATEGORY_TO_ID_MAP.put("Malicious Site", 580L);
        CATEGORY_TO_ID_MAP.put("Phish Site", 581L);
        CATEGORY_TO_ID_MAP.put("Spam", 582L);
        CATEGORY_TO_ID_MAP.put("Ad Fraud", 583L);
        CATEGORY_TO_ID_MAP.put("Hacking", 584L);
        CATEGORY_TO_ID_MAP.put("Malware Distribution Point", 586L);
        CATEGORY_TO_ID_MAP.put("Spyware & Questionable Software", 587L);
        CATEGORY_TO_ID_MAP.put("Attack", 588L);
        CATEGORY_TO_ID_MAP.put("Cryptocurrency Mining", 589L);
        CATEGORY_TO_ID_MAP.put("DGA", 594L);
        CATEGORY_TO_ID_MAP.put("Miscellaneous", 595L);
    }

    public static Long getCategoryId(String urlfCategory) {
        return CATEGORY_TO_ID_MAP.getOrDefault(urlfCategory, -1L);
    }

    public static ArrayList<String> parseUrlfCategory(String urlfCategoryList) {
        Gson gson = new Gson();
        Type listType = new TypeToken<List<String>>() {}.getType();
        return gson.fromJson(urlfCategoryList, listType);
    }
}
