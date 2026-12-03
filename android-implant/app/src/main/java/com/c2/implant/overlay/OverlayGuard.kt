package com.c2.implant.overlay

import android.app.Service
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.Intent
import android.graphics.PixelFormat
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Full-screen touch-blocking overlay while the Settings uninstall
 * confirmation screen is in the foreground.
 *
 * Bypassed by: adb uninstall, OEM recovery, custom ROMs that route the
 * gesture around the window, and any app with REQUEST_DELETE_PACKAGES.
 * Documented, not pretended away.
 */
class OverlayGuard : Service() {

    private lateinit var windowManager: WindowManager
    private var overlayView: FrameLayout? = null
    private val handler = Handler(Looper.getMainLooper())
    private val isRunning = AtomicBoolean(false)

    private val pollRunnable = object : Runnable {
        override fun run() {
            if (isUninstallScreenActive()) showOverlay() else removeOverlay()
            if (isRunning.get()) handler.postDelayed(this, POLL_INTERVAL_MS)
        }
    }

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        isRunning.set(true)
        handler.post(pollRunnable)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_STICKY

    override fun onBind(intent: Intent?): IBinder? = null

    private fun isUninstallScreenActive(): Boolean {
        val usm = getSystemService(Context.USAGE_STATS_SERVICE) as? UsageStatsManager
            ?: return false
        val now = System.currentTimeMillis()
        val windowStart = now - POLL_INTERVAL_MS - EVENT_SLACK_MS
        val events = usm.queryEvents(windowStart, now) ?: return false
        val event = UsageEvents.Event()
        var lastPkg: String? = null
        var lastClass: String? = null
        while (events.hasNextEvent()) {
            events.getNextEvent(event)
            val t = event.eventType
            if (t == UsageEvents.Event.MOVE_TO_FOREGROUND ||
                (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q &&
                        t == UsageEvents.Event.ACTIVITY_RESUMED)
            ) {
                lastPkg = event.packageName
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    lastClass = event.className
                }
            }
        }
        if (lastPkg != "com.android.settings") return false
        return lastClass == null ||
                lastClass.contains("InstalledAppDetails") ||
                lastClass.contains("Uninstall") ||
                lastClass.contains("AppInfo")
    }

    private fun showOverlay() {
        if (overlayView != null) return
        if (!Settings.canDrawOverlays(this)) return

        val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        else
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            type,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                    WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                    WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
                    WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.CENTER }

        val view = FrameLayout(this).apply {
            setBackgroundColor(0x66000000)
            isClickable = true
            isFocusable = true
            setOnTouchListener { _, _ -> true }
        }
        view.measure(
            View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED),
            View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED)
        )
        view.layout(0, 0, view.measuredWidth, view.measuredHeight)

        try {
            windowManager.addView(view, params)
            overlayView = view
            active.set(true)
        } catch (e: Exception) {
            e.printStackTrace()
            overlayView = null
        }
    }

    private fun removeOverlay() {
        val v = overlayView ?: return
        try { windowManager.removeView(v) } catch (_: Exception) { }
        overlayView = null
        active.set(false)
    }

    override fun onDestroy() {
        super.onDestroy()
        isRunning.set(false)
        handler.removeCallbacks(pollRunnable)
        removeOverlay()
    }

    companion object {
        private const val POLL_INTERVAL_MS = 1500L
        private const val EVENT_SLACK_MS = 500L
        private val active = AtomicBoolean(false)
        fun isActive(): Boolean = active.get()
    }
}
