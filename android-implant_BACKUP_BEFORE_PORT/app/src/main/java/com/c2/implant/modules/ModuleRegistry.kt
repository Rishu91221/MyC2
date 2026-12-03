package com.c2.implant.modules

import android.content.Context
import kotlinx.serialization.json.*
import java.util.concurrent.ConcurrentHashMap

class ModuleRegistry {
    private val modules = ConcurrentHashMap<String, Module>()
    private val json = Json { ignoreUnknownKeys = true }
    private var appCtx: Context? = null

    fun setContext(ctx: Context) { appCtx = ctx.applicationContext }
    fun register(m: Module) { modules[m.name] = m }
    fun all(): Collection<Module> = modules.values

    suspend fun dispatch(payload: String): String {
        val ctx = appCtx ?: return err("no_context")
        return try {
            val trimmed = payload.trim()
            val parsed = json.parseToJsonElement(trimmed)
            val obj: JsonObject = when (parsed) {
                is JsonObject -> parsed
                is JsonPrimitive -> {
                    val content = parsed.content
                    val inner = json.parseToJsonElement(content)
                    if (inner is JsonObject) inner else return err("bad_payload")
                }
                else -> return err("bad_payload_type")
            }
            val cmd = obj["cmd"]?.jsonPrimitive?.content
                ?: return err("no_cmd")
            val args = obj["args"]?.jsonObject ?: JsonObject(emptyMap())
            val m = modules[cmd] ?: return err("unknown_cmd:$cmd")
            val result = m.execute(ctx, args)
            result.toString()
        } catch (t: Throwable) {
            err("dispatch_failed:${t.message}")
        }
    }

    private fun err(msg: String): String =
        buildJsonObject {
            put("status", "error")
            put("error", msg)
        }.toString()
}