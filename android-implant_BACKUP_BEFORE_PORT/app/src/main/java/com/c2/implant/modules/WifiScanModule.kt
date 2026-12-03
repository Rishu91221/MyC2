package com.c2.implant.modules

import android.annotation.SuppressLint
import android.content.Context
import android.net.wifi.WifiManager
import com.c2.implant.core.J
import kotlinx.coroutines.delay
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

class WifiScanModule : Module {
    override val name = "wifi_scan"

    @SuppressLint("MissingPermission")
    override suspend fun execute(ctx: Context, args: JsonObject): JsonObject {
        val wm = ctx.applicationContext
            .getSystemService(Context.WIFI_SERVICE) as? WifiManager
            ?: return J.obj().put("status", "error")
                .put("error", "no_wifi_manager").build()
        try { wm.startScan() } catch (_: Throwable) {}
        delay(1500)
        val results = try { wm.scanResults } catch (t: Throwable) {
            return J.obj().put("status", "error")
                .put("error", "scan_failed:${t.message}").build()
        }
        val arr = results.map { r ->
            J.obj()
                .put("ssid", r.SSID ?: "")
                .put("bssid", r.BSSID ?: "")
                .put("level", r.level)
                .put("frequency", r.frequency)
                .put("capabilities", r.capabilities ?: "")
                .build()
        }
        return J.obj().put("status", "ok").putArray("networks", arr).build()
    }
}
