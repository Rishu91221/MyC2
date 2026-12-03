package com.c2.implant.net

import java.util.concurrent.atomic.AtomicLong

class FallbackLadder(private val channels: List<Channel>) {
    data class Channel(val name: String, val sender: (ByteArray) -> ByteArray?)

    private val failures = LinkedHashMap<String, Int>()
    private val backoffUntil = LinkedHashMap<String, AtomicLong>()

    init {
        for (c in channels) {
            failures[c.name] = 0
            backoffUntil[c.name] = AtomicLong(0)
        }
    }

    @Synchronized
    fun nextChannel(): Channel? {
        val now = System.currentTimeMillis()
        for (c in channels) {
            if (now >= (backoffUntil[c.name]?.get() ?: 0L)) return c
        }
        channels.firstOrNull()?.let {
            backoffUntil[it.name]?.set(0)
            return it
        }
        return null
    }

    @Synchronized
    fun reportSuccess(name: String) {
        failures[name] = 0
        backoffUntil[name]?.set(0)
    }

    @Synchronized
    fun reportFailure(name: String) {
        val f = (failures[name] ?: 0) + 1
        failures[name] = f
        var delay = 1000L
        repeat(f - 1) { delay = (delay * 2).coerceAtMost(300000L) }
        backoffUntil[name]?.set(System.currentTimeMillis() + delay)
    }

    fun send(payload: ByteArray): ByteArray? {
        val c = nextChannel() ?: return null
        return try {
            val resp = c.sender(payload)
            if (resp != null) reportSuccess(c.name) else reportFailure(c.name)
            resp
        } catch (_: Throwable) {
            reportFailure(c.name)
            null
        }
    }
}
