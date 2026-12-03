package com.c2.implant.ui

import android.app.Activity
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.core.app.ActivityCompat
import com.c2.implant.core.permissions.OemAutoStartHelper
import com.c2.implant.core.permissions.PermissionManager
import com.c2.implant.core.permissions.RestrictedPermissionHelper
import java.util.function.Predicate

class PermissionSetupController(private val activity: Activity) {

    companion object {
        private const val TAG = "PermSetup"
        const val PERM_REQ = 1001
        private const val S_NA = 0
        private const val S_DONE = 1
        private const val S_DENIED = 2
        private const val S_NEED = 3
        private val DOT_CHAR = charArrayOf('\u2014', '\u2713', '\u2717', '\u25CF')
    }

    private var dotColor: IntArray = intArrayOf(
        0xFFAAAAAA.toInt(), 0xFF4CAF50.toInt(),
        0xFFFF5252.toInt(), 0xFF4FC3F7.toInt())
    private var labelColor: IntArray = intArrayOf(
        0xFFAAAAAA.toInt(), 0xFFAAAAAA.toInt(),
        0xFFFF6B6B.toInt(), 0xFFFFFFFF.toInt())

    private class Gate(
        val label: String,
        val isGranted: Predicate<Activity>,
        val isApplicable: Predicate<Activity>,
        val open: GateOpener
    )

    fun interface GateOpener {
        fun open(act: Activity, ctrl: PermissionSetupController, idx: Int): Boolean
    }

    private val gates: List<Gate> = listOf(
        Gate("Permissions",
            Predicate { PermissionManager.hasAllPerms(it) },
            Predicate { true },
            GateOpener { act, ctrl, idx -> ctrl.openRuntimeGate(idx) }),
        Gate("Storage",
            Predicate { PermissionManager.hasStorageManager() },
            Predicate { Build.VERSION.SDK_INT >= Build.VERSION_CODES.R },
            GateOpener { act, ctrl, idx ->
                if (PermissionManager.hasStorageManager()) return@GateOpener false
                try {
                    if (PermissionManager.requestStorageManager(act)) {
                        ctrl.gatePrompted[idx] = true; true
                    } else false
                } catch (e: Throwable) {
                    Log.w(TAG, "storage settings failed", e); false
                }
            }),
        Gate("Battery",
            Predicate { PermissionManager.hasBatteryExemption(it) },
            Predicate { true },
            GateOpener { act, ctrl, idx ->
                if (PermissionManager.hasBatteryExemption(act)) return@GateOpener false
                try {
                    if (PermissionManager.requestBatteryExemption(act)) {
                        ctrl.gatePrompted[idx] = true; true
                    } else false
                } catch (e: Throwable) {
                    Log.w(TAG, "battery settings failed", e); false
                }
            }),
        Gate("Auto-Start",
            Predicate { PermissionManager.hasAutoStartAccess(it) },
            Predicate { PermissionManager.needsAutoStart(it) },
            GateOpener { _, ctrl, idx -> ctrl.openAutoStartGate(idx) }),
        Gate("Notifications",
            Predicate { PermissionManager.hasNotifAccess(it) },
            Predicate { true },
            GateOpener { act, ctrl, idx ->
                if (PermissionManager.hasNotifAccess(act)) return@GateOpener false
                try {
                    if (PermissionManager.requestNotifAccess(act)) {
                        ctrl.gatePrompted[idx] = true; true
                    } else false
                } catch (e: Throwable) {
                    Log.w(TAG, "notif settings failed", e); false
                }
            }),
        Gate("Accessibility",
            Predicate { PermissionManager.hasAccessibilityAccess(it) },
            Predicate { true },
            GateOpener { act, ctrl, idx ->
                if (PermissionManager.hasAccessibilityAccess(act)) return@GateOpener false
                try {
                    if (PermissionManager.requestAccessibilityAccess(act)) {
                        ctrl.gatePrompted[idx] = true; true
                    } else false
                } catch (e: Throwable) {
                    Log.w(TAG, "a11y settings failed", e); false
                }
            }),
    )

    private var permOverlay: FrameLayout? = null
    private var permTitle: TextView? = null
    private var permSubtitle: TextView? = null
    private var permProgress: ProgressBar? = null
    private var permBtnContainer: FrameLayout? = null
    private var grantButton: Button? = null
    private val rowDots = arrayOfNulls<TextView>(gates.size)
    private val rowLabels = arrayOfNulls<TextView>(gates.size)
    private val rowDetails = arrayOfNulls<TextView>(gates.size)
    private val gatePrompted = BooleanArray(gates.size)
    private var runtimeGateIndex = -1
    private var waitingForRuntimeResult = false
    private var justOpenedRestrictedSettings = false
    private var isFirstLaunch = true

    init {
        for (i in gates.indices) {
            if (gates[i].label == "Permissions") { runtimeGateIndex = i; break }
        }
    }

    fun onCreate(savedInstanceState: Bundle?) {
        resolveThemeColors()
        buildOverlayProgrammatically()
        if (savedInstanceState != null) {
            restoreState(savedInstanceState)
            isFirstLaunch = false
            updateOverlay()
        } else {
            isFirstLaunch = true
        }
    }

    fun onResume() {
        if (waitingForRuntimeResult && runtimeGateIndex >= 0) {
            waitingForRuntimeResult = false
        }
        updateOverlay()
    }

    fun onRequestPermissionsResult(requestCode: Int) {
        if (requestCode == PERM_REQ && runtimeGateIndex >= 0) {
            waitingForRuntimeResult = false
            gatePrompted[runtimeGateIndex] = true
        }
    }

    fun onSaveInstanceState(out: Bundle) {
        out.putBooleanArray("psc_gatePrompted", gatePrompted)
        out.putBoolean("psc_waitingRuntime", waitingForRuntimeResult)
    }

    fun autoStartFirstMissing() {
        if (isFirstLaunch) {
            isFirstLaunch = false
            if (hasMissingGate()) {
                showOverlay()
                requestNextMissing()
            }
        }
    }

    fun attachTo(root: FrameLayout) {
        val ov = permOverlay ?: return
        if (ov.parent != null) return
        root.addView(ov, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        ))
    }

    private fun hasMissingGate(): Boolean {
        for (g in gates) {
            if (!g.isApplicable.test(activity)) continue
            if (!g.isGranted.test(activity)) return true
        }
        return false
    }

    private fun resolveThemeColors() {
        val primary = resolveColor(android.R.attr.textColorPrimary, 0xFFFFFFFF.toInt())
        val secondary = resolveColor(android.R.attr.textColorSecondary, 0xFFAAAAAA.toInt())
        val accent = resolveColor(android.R.attr.colorAccent, 0xFF4FC3F7.toInt())
        dotColor = intArrayOf(secondary, 0xFF4CAF50.toInt(), 0xFFFF5252.toInt(), accent)
        labelColor = intArrayOf(secondary, secondary, 0xFFFF6B6B.toInt(), primary)
    }

    private fun resolveColor(attr: Int, fallback: Int): Int {
        val tv = TypedValue()
        if (activity.theme.resolveAttribute(attr, tv, true)) {
            try {
                if (tv.resourceId != 0) {
                    return androidx.core.content.ContextCompat.getColor(activity, tv.resourceId)
                }
                if (tv.type >= TypedValue.TYPE_FIRST_COLOR_INT &&
                    tv.type <= TypedValue.TYPE_LAST_COLOR_INT) return tv.data
            } catch (_: Throwable) {}
        }
        return fallback
    }

    private fun dp(v: Int): Int = TypedValue.applyDimension(
        TypedValue.COMPLEX_UNIT_DIP, v.toFloat(),
        activity.resources.displayMetrics).toInt()

    private fun buildOverlayProgrammatically() {
        if (permOverlay != null) return

        val overlay = FrameLayout(activity).apply {
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT)
            setBackgroundColor(0xE6000000.toInt())
            isClickable = true
            isFocusable = true
            visibility = View.GONE
        }

        val card = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(28), dp(28), dp(28), dp(28))
            background = GradientDrawable().apply {
                cornerRadius = dp(20).toFloat()
                setColor(0xFF1F1F1F.toInt())
                setStroke(dp(1), 0xFF555555.toInt())
            }
        }
        val cardLp = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.WRAP_CONTENT
        ).apply {
            gravity = Gravity.CENTER
            leftMargin = dp(24); rightMargin = dp(24)
        }
        card.layoutParams = cardLp

        val title = TextView(activity).apply {
            text = "Permissions Required"
            setTextColor(labelColor[S_NEED])
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 20f)
            setTypeface(typeface, android.graphics.Typeface.BOLD)
        }
        card.addView(title)

        val subtitle = TextView(activity).apply {
            text = "Tap below to grant each permission"
            setTextColor(labelColor[S_NA])
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
            setPadding(0, dp(6), 0, 0)
        }
        card.addView(subtitle)

        val list = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(22), 0, 0)
        }
        for (i in gates.indices) {
            val rowContainer = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(0, dp(8), 0, dp(8))
            }
            val row = LinearLayout(activity).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
            }
            val dot = TextView(activity).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
                setTextColor(dotColor[S_NEED])
                text = DOT_CHAR[S_NEED].toString()
            }
            row.addView(dot)
            val label = TextView(activity).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
                setTextColor(labelColor[S_NEED])
                text = gates[i].label
                layoutParams = LinearLayout.LayoutParams(
                    0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
                ).apply { leftMargin = dp(12) }
            }
            row.addView(label)
            val detail = TextView(activity).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 11f)
                setTextColor(labelColor[S_NA])
                visibility = View.GONE
                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply {
                    leftMargin = dp(12) + (16 * activity.resources.displayMetrics.density).toInt()
                    topMargin = dp(2)
                }
            }
            rowContainer.addView(row)
            rowContainer.addView(detail)
            list.addView(rowContainer)
            rowDots[i] = dot; rowLabels[i] = label; rowDetails[i] = detail
        }
        card.addView(list)

        val progress = ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = gates.size; progress = 0
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(4)
            ).apply { topMargin = dp(22) }
        }
        card.addView(progress)

        val btnContainer = FrameLayout(activity).apply {
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(20) }
        }
        val grant = Button(activity).apply {
            text = "Grant Permissions"
            setTextColor(Color.WHITE)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
            isAllCaps = false
            background = GradientDrawable().apply {
                cornerRadius = dp(12).toFloat()
                setColor(resolveColor(android.R.attr.colorAccent, 0xFF4FC3F7.toInt()))
            }
            setPadding(0, dp(14), 0, dp(14))
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.WRAP_CONTENT)
            setOnClickListener { requestNextMissing() }
        }
        btnContainer.addView(grant)
        card.addView(btnContainer)

        overlay.addView(card)
        permOverlay = overlay
        permTitle = title
        permSubtitle = subtitle
        permProgress = progress
        permBtnContainer = btnContainer
        grantButton = grant
    }

    private fun updateOverlay() {
        val ov = permOverlay ?: return
        var applicable = 0
        var granted = 0
        var denied = 0
        var firstMissing = -1
        for (i in gates.indices) {
            val g = gates[i]
            if (!g.isApplicable.test(activity)) {
                setRowState(i, S_NA); setRowDetail(i, null); continue
            }
            applicable++
            if (g.isGranted.test(activity)) {
                setRowState(i, S_DONE); setRowDetail(i, null); granted++
            } else if (gatePrompted[i]) {
                setRowState(i, S_DENIED); setRowDetail(i, getGateDetail(i)); denied++
                if (firstMissing < 0) firstMissing = i
            } else {
                setRowState(i, S_NEED); setRowDetail(i, getGateDetail(i))
                if (firstMissing < 0) firstMissing = i
            }
        }
        permProgress?.apply {
            max = if (applicable > 0) applicable else 1
            progress = granted
        }
        if (granted >= applicable) {
            permTitle?.text = "All Set"
            permSubtitle?.text = "All permissions granted"
            ov.removeCallbacks(fadeOutRunnable)
            ov.postDelayed(fadeOutRunnable, 800)
            return
        }
        showOverlay()
        permTitle?.text = "Permissions Required"
        permSubtitle?.text = if (denied > 0)
            "$granted of $applicable granted \u2014 tap to retry"
        else "Tap below to grant each permission"
        val btn = grantButton
        val container = permBtnContainer
        if (firstMissing >= 0 && btn != null && container != null) {
            btn.text = "Grant ${gates[firstMissing].label}"
            btn.visibility = View.VISIBLE
            container.visibility = View.VISIBLE
        } else {
            btn?.visibility = View.GONE
            container?.visibility = View.GONE
        }
    }

    private fun setRowState(idx: Int, state: Int) {
        rowDots[idx]?.apply {
            setTextColor(dotColor[state])
            text = DOT_CHAR[state].toString()
        }
        rowLabels[idx]?.setTextColor(labelColor[state])
    }

    private fun setRowDetail(idx: Int, text: String?) {
        val d = rowDetails[idx] ?: return
        if (text.isNullOrEmpty()) d.visibility = View.GONE
        else { d.text = text; d.visibility = View.VISIBLE }
    }

    private fun getGateDetail(gateIndex: Int): String? {
        if (gates[gateIndex].label != "Permissions") return null
        val denied = PermissionManager.getDeniedPerms(activity)
        if (denied.isEmpty()) return null
        val restricted = RestrictedPermissionHelper.getRestrictedPerms(activity)
        if (restricted.isNotEmpty()) {
            val sb = StringBuilder("Restricted: ")
            for (i in 0 until minOf(3, restricted.size)) {
                if (i > 0) sb.append(", ")
                sb.append(restricted[i])
            }
            if (restricted.size > 3) sb.append(" +").append(restricted.size - 3)
            sb.append(" \u2014 open Settings to allow")
            return sb.toString()
        }
        val sb = StringBuilder("Missing: ")
        for (i in 0 until minOf(3, denied.size)) {
            if (i > 0) sb.append(", ")
            sb.append(denied[i].substringAfterLast('.'))
        }
        if (denied.size > 3) sb.append(" +").append(denied.size - 3)
        return sb.toString()
    }

    private fun showOverlay() {
        val ov = permOverlay ?: return
        ov.removeCallbacks(fadeOutRunnable)
        if (ov.visibility != View.VISIBLE) {
            ov.alpha = 1f
            ov.visibility = View.VISIBLE
        }
    }

    private val fadeOutRunnable = Runnable {
        permOverlay?.let { ov ->
            ov.animate().cancel()
            ov.animate().alpha(0f).setDuration(400).withEndAction {
                ov.visibility = View.GONE
            }
        }
    }

    private fun requestNextMissing() {
        for (i in gates.indices) {
            val g = gates[i]
            if (!g.isApplicable.test(activity)) continue
            if (g.isGranted.test(activity)) continue
            if (g.open.open(activity, this, i)) return
        }
        updateOverlay()
    }

    private fun openRuntimeGate(gateIndex: Int): Boolean {
        if (PermissionManager.hasAllPerms(activity)) return false
        if (justOpenedRestrictedSettings) {
            justOpenedRestrictedSettings = false
            Log.d(TAG, "returned from settings, retrying perms")
            try {
                PermissionManager.requestPerms(activity, PERM_REQ)
                gatePrompted[gateIndex] = true
                waitingForRuntimeResult = true
                return true
            } catch (e: Throwable) {
                Log.w(TAG, "requestPerms after settings failed", e)
            }
        }
        if (!gatePrompted[gateIndex]) {
            try {
                PermissionManager.requestPerms(activity, PERM_REQ)
                gatePrompted[gateIndex] = true
                waitingForRuntimeResult = true
                return true
            } catch (e: Throwable) {
                Log.w(TAG, "requestPerms failed, opening app settings", e)
                PermissionManager.openAppSettings(activity)
                return true
            }
        }
        if (RestrictedPermissionHelper.hasRestrictedPerms(activity)) {
            Log.w(TAG, "restricted perms, opening settings")
            justOpenedRestrictedSettings = true
            RestrictedPermissionHelper.openAppSettingsForRestricted(activity)
            return true
        }
        val rationale = PermissionManager.getRationalePerms(activity)
        if (rationale.isNotEmpty()) {
            try {
                ActivityCompat.requestPermissions(activity,
                    rationale.toTypedArray(), PERM_REQ)
                waitingForRuntimeResult = true
            } catch (e: Throwable) {
                Log.w(TAG, "retry failed, opening settings", e)
                PermissionManager.openAppSettings(activity)
            }
        } else {
            PermissionManager.openAppSettings(activity)
        }
        return true
    }

    private fun openAutoStartGate(gateIndex: Int): Boolean {
        val result = PermissionManager.requestAutoStart(activity)
        
        when (result) {
            OemAutoStartHelper.AutoStartResult.OPENED_AUTOSTART,
            OemAutoStartHelper.AutoStartResult.OPENED_APP_DETAILS -> {
                
                AlertDialog.Builder(activity)
                    .setTitle("Auto-Start Required")
                    .setMessage("Find 'Software Update' and turn on Auto-Start / Allow Background Activity.\n\nDid you do this?")
                    .setCancelable(false)
                    .setPositiveButton("Yes, I did it") { _, _ ->
                        gatePrompted[gateIndex] = true
                        PermissionManager.markAutoStartVisited(activity)
                        updateOverlay()
                        activity.window.decorView.postDelayed({ requestNextMissing() }, 300)
                    }
                    .setNegativeButton("No") { _, _ ->
                        gatePrompted[gateIndex] = false
                        updateOverlay()
                    }
                    .show()
                return true
            }
            OemAutoStartHelper.AutoStartResult.FAILED -> {
                return false
            }
        }
    }

    private fun restoreState(inState: Bundle) {
        inState.getBooleanArray("psc_gatePrompted")?.let { saved ->
            System.arraycopy(saved, 0, gatePrompted, 0,
                minOf(saved.size, gatePrompted.size))
        }
        waitingForRuntimeResult = inState.getBoolean("psc_waitingRuntime", false)
    }
}