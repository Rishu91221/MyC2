package com.c2.implant.anti

import java.io.File

object AntiPtrace {
    fun detect(): Boolean {
        val f = File("/proc/self/status")
        if (!f.exists()) return false
        return try {
            val line = f.readLines().firstOrNull { it.startsWith("TracerPid:") }
            if (line == null) false
            else {
                val pid = line.substringAfter(":").trim().toIntOrNull() ?: 0
                pid != 0
            }
        } catch (_: Throwable) { false }
    }
}