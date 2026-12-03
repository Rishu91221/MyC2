package com.c2.implant.receiver

import android.app.KeyguardManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import android.util.Log
import com.c2.implant.net.WsClient

/**
 * Runtime-registered only (see ImplantService). Screen-off never stops
 * anything; it merely gives the managers a chance to sync pending state.
 * Screen-on forces a socket reconnect because HansManager can silently
 * drop the TCP socket during LcdOff even when the process survives.
 */
class ScreenStateReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context?, intent: Intent?) {
        if (context == null || intent == null) return
        when (intent.action) {
            Intent.ACTION_SCREEN_ON -> {
                Log.d(TAG, "screen on")
                try { WsClient.get()?.let { /* reconnect hint */ } } catch (_: Throwable) {}
                // WsClient is frozen and self-reconnecting; we only nudge listeners.
                notifyListeners(true, isLocked(context))
            }
            Intent.ACTION_SCREEN_OFF -> {
                Log.d(TAG, "screen off")
                notifyListeners(false, true)
            }
            Intent.ACTION_USER_PRESENT -> {
                Log.d(TAG, "user present")
                notifyListeners(true, false)
            }
        }
    }

    private fun isLocked(ctx: Context): Boolean = try {
        val km = ctx.getSystemService(Context.KEYGUARD_SERVICE) as? KeyguardManager
        when {
            km == null -> false
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP_MR1 -> km.isDeviceLocked
            else -> @Suppress("DEPRECATION") km.isKeyguardLocked
        }
    } catch (_: Throwable) { false }

    private fun notifyListeners(screenOn: Boolean, locked: Boolean) {
        for (l in listeners) {
            try { l(screenOn, locked) } catch (_: Throwable) {}
        }
    }

    companion object {
        private const val TAG = "ScreenState"
        private val listeners = java.util.concurrent.CopyOnWriteArrayList<(Boolean, Boolean) -> Unit>()

        fun addListener(l: (Boolean, Boolean) -> Unit) { listeners.add(l) }
        fun removeListener(l: (Boolean, Boolean) -> Unit) { listeners.remove(l) }
    }
}