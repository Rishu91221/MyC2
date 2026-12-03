package com.c2.implant.modules

import android.content.Context
import kotlinx.serialization.json.*

class ScreenshotModule : Module {
    override val name = "screenshot"

    override suspend fun execute(ctx: Context,
                                 args: JsonObject): JsonObject {
        return buildJsonObject {
            put("status", "error")
            put("error", "projection_not_granted")
        }
    }
}
