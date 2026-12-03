package com.c2.implant.anti

import java.io.File

object AntiXposed {
    fun detect(): Boolean = checkClasses() || checkJar()

    private fun checkClasses(): Boolean {
        return try {
            Class.forName("de.robv.android.xposed.XposedBridge")
            true
        } catch (_: Throwable) { false }
    }

    private fun checkJar(): Boolean {
        val candidates = listOf(
            "/system/framework/XposedBridge.jar",
            "/system/lib/libxposed_art.so",
            "/system/lib64/libxposed_art.so",
        )
        for (c in candidates) {
            try { if (File(c).exists()) return true } catch (_: Throwable) {}
        }
        return false
    }
}
