package com.c2.implant.modules

import android.content.Context
import android.content.pm.PackageManager
import kotlinx.serialization.json.*

class AppListModule : Module {
    override val name = "apps"

    override suspend fun execute(ctx: Context,
                                 args: JsonObject): JsonObject {
        return try {
            val pm = ctx.packageManager
            val list = pm.getInstalledApplications(
                PackageManager.GET_META_DATA).map { app ->
                buildJsonObject {
                    put("package", app.packageName)
                    put("label", pm.getApplicationLabel(app).toString())
                    put("system",
                        (app.flags and
                            android.content.pm.ApplicationInfo.FLAG_SYSTEM) != 0)
                    put("uid", app.uid)
                }
            }
            buildJsonObject {
                put("status", "ok")
                put("count", list.size)
                put("apps", JsonArray(list))
            }
        } catch (t: Throwable) {
            buildJsonObject {
                put("status", "error")
                put("error", "apps_failed:${t.message}")
            }
        }
    }
}
