package com.c2.implant.core

import android.content.Context

/**
 * Persists the Double Ratchet state between process restarts. Uses the
 * existing Keystore-backed SecureStore for at-rest encryption, under a
 * separate prefs key from ConfigStore.
 */
object RatchetStore {
    private const val PREFS = "implant_ratchet_v1"
    private const val KEY = "state"

    fun save(ctx: Context, ratchet: DoubleRatchet) {
        try {
            val blob = ratchet.serialize().toByteArray()
            val enc = SecureStore.encrypt(ctx, blob)
            ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY,
                    android.util.Base64.encodeToString(
                        enc, android.util.Base64.NO_WRAP))
                .apply()
        } catch (_: Throwable) {}
    }

    fun load(ctx: Context): DoubleRatchet? {
        val s = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(KEY, null) ?: return null
        return try {
            val raw = android.util.Base64.decode(s, android.util.Base64.NO_WRAP)
            val dec = SecureStore.decrypt(ctx, raw) ?: return null
            DoubleRatchet.fromString(dec.decodeToString())
        } catch (_: Throwable) { null }
    }

    fun clear(ctx: Context) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(KEY).apply()
    }
}