package com.c2.implant.anti

object AntiEmulator {
    fun isProbablyEmulator(): Boolean {
        val fp = android.os.Build.FINGERPRINT.lowercase()
        val model = android.os.Build.MODEL.lowercase()
        val prod = android.os.Build.PRODUCT.lowercase()
        val hard = android.os.Build.HARDWARE.lowercase()
        return fp.startsWith("generic") || fp.contains("vbox") ||
            fp.contains("test-keys") || model.contains("google_sdk") ||
            model.contains("emulator") ||
            prod.contains("sdk") || hard.contains("goldfish") ||
            hard.contains("ranchu")
    }
}
