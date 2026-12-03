package com.c2.implant.net

import okhttp3.OkHttpClient
import okhttp3.Request
import java.util.Random
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

class CoverTraffic(
    private val endpoints: List<String> = DEFAULT_ENDPOINTS,
    private val minDelayMs: Int = 30000,
    private val maxDelayMs: Int = 90000,
) {
    private val running = AtomicBoolean(false)
    private val rnd = Random()
    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    fun start() {
        if (running.getAndSet(true)) return
        Thread {
            while (running.get()) {
                try {
                    val url = endpoints[rnd.nextInt(endpoints.size)]
                    try {
                        http.newCall(Request.Builder().url(url).head().build())
                            .execute().close()
                    } catch (_: Throwable) {}
                    val delay = if (maxDelayMs > minDelayMs)
                        minDelayMs + rnd.nextInt(maxDelayMs - minDelayMs)
                    else minDelayMs
                    Thread.sleep(delay.toLong())
                } catch (_: InterruptedException) { return@Thread }
                catch (_: Throwable) {}
            }
        }.apply { isDaemon = true }.start()
    }

    fun stop() { running.set(false) }

    companion object {
        val DEFAULT_ENDPOINTS = listOf(
            "https://www.google.com",
            "https://www.cloudflare.com",
            "https://www.microsoft.com",
            "https://www.wikipedia.org",
        )
    }
}
