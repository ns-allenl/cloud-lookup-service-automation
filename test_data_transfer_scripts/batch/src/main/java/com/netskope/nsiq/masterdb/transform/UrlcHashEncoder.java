package com.netskope.nsiq.masterdb.transform;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public class UrlcHashEncoder {
    public static String encode(String url) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] encodedBytes = digest.digest(url.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            return bytesToHex(encodedBytes);
        } catch (NoSuchAlgorithmException e) {
            return url;
        }
    }

    private static String bytesToHex(byte[] hashBytes) {
        StringBuilder hexString = new StringBuilder(2 * hashBytes.length);
        for (byte b : hashBytes) {
            String hex = Integer.toHexString(0xff & b);
            if (hex.length() == 1) {
                hexString.append('0');
            }
            hexString.append(hex);
        }
        return hexString.toString();
    }
}
