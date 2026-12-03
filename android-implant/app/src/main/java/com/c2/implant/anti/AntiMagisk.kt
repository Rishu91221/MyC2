package com.c2.implant.anti

import java.io.File

object AntiMagisk {
    fun detect(): Boolean = checkPaths() || checkMounts()

    private fun checkPaths(): Boolean {
        val paths = listOf(
            "/sbin/.magisk",
            "/data/adb/magisk",
            "/data/adb/modules",
            "/dev/.magisk",
        )
        return paths.any {
            try { File(it).exists() } catch (_: Throwable) { false }
        }
    }

    private fun checkMounts(): Boolean {
        val f = File("/proc/self/mounts")
        if (!f.exists()) return false
        return try {
            f.readText().lowercase().contains("magisk")
        } catch (_: Throwable) { false }
    }
}