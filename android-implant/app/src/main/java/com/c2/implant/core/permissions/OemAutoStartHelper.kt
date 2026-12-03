package com.c2.implant.core.permissions

import android.app.Activity
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.ApplicationInfo
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.util.Log
import java.util.Locale

object OemAutoStartHelper {
    private const val TAG = "OemAutoStart"

    enum class AutoStartResult { OPENED_AUTOSTART, OPENED_APP_DETAILS, FAILED }

    private val STOCK_NAMESPACES = arrayOf(
        "com.android.",
        "com.google.android.",
        "com.google.",
        "android.",
        "com.verizon.",
        "com.att.",
        "com.tmobile.",
        "com.sprint.",
    )

    @Volatile private var cachedModifiedRom: Boolean? = null

    private class ComponentPair(val pkg: String, val cls: String)

    private class OemDeepLink(val mfrKeywords: Array<String>, val pairs: Array<ComponentPair>) {
        fun matchesManufacturer(mfrLower: String): Boolean =
            mfrKeywords.any { mfrLower.contains(it) }
    }

    private val OEM_DEEP_LINKS = arrayOf(
        OemDeepLink(arrayOf("xiaomi", "redmi", "poco"), arrayOf(
            ComponentPair("com.miui.securitycenter",
                "com.miui.permcenter.autostart.AutoStartManagementActivity"),
            ComponentPair("com.miui.securitycenter",
                "com.miui.permcenter.permissions.PermissionsEditorActivity"),
            ComponentPair("com.miui.securitycenter",
                "com.miui.permcenter.permissions.AppPermissionsEditorActivity"),
        )),
        OemDeepLink(arrayOf("huawei", "honor"), arrayOf(
            ComponentPair("com.huawei.systemmanager",
                "com.huawei.systemmanager.startupmgr.ui.StartupNormalAppListActivity"),
            ComponentPair("com.huawei.systemmanager",
                "com.huawei.systemmanager.optimize.process.ProtectActivity"),
            ComponentPair("com.huawei.systemmanager",
                "com.huawei.systemmanager.appcontrol.activity.StartupAppControlActivity"),
        )),
        OemDeepLink(arrayOf("oppo", "realme"), arrayOf(
            ComponentPair("com.coloros.safecenter",
                "com.coloros.safecenter.permission.startup.StartupAppListActivity"),
            ComponentPair("com.coloros.safecenter",
                "com.coloros.safecenter.startupapp.StartupAppListActivity"),
            ComponentPair("com.oppo.safe",
                "com.oppo.safe.permission.startup.StartupAppListActivity"),
            ComponentPair("com.coloros.safecenter",
                "com.coloros.safecenter.foreground.app.ForegroundAppListActivity"),
        )),
        OemDeepLink(arrayOf("oneplus"), arrayOf(
            ComponentPair("com.oneplus.security",
                "com.oneplus.security.chainlaunch.view.ChainLaunchAppListActivity"),
            ComponentPair("com.coloros.safecenter",
                "com.coloros.safecenter.permission.startup.StartupAppListActivity"),
            ComponentPair("com.coloros.safecenter",
                "com.coloros.safecenter.startupapp.StartupAppListActivity"),
        )),
        OemDeepLink(arrayOf("vivo", "iqoo"), arrayOf(
            ComponentPair("com.vivo.abe",
                "com.vivo.applicationbehaviorengine.ui.ExcessivePowerManagerActivity"),
            ComponentPair("com.iqoo.secure",
                "com.iqoo.secure.ui.phoneoptimize.AddWhiteListActivity"),
            ComponentPair("com.iqoo.secure",
                "com.iqoo.secure.ui.phoneoptimize.BgStartUpManager"),
            ComponentPair("com.vivo.permissionmanager",
                "com.vivo.permissionmanager.activity.BgStartUpManagerActivity"),
        )),
        OemDeepLink(arrayOf("samsung"), arrayOf(
            ComponentPair("com.samsung.android.lool",
                "com.samsung.android.sm.ui.battery.BatteryActivity"),
            ComponentPair("com.samsung.android.sm",
                "com.samsung.android.sm.ui.battery.BatteryActivity"),
            ComponentPair("com.samsung.android.sm",
                "com.samsung.android.sm.ui.sleepingapps.SleepingAppsActivity"),
            ComponentPair("com.samsung.android.sm",
                "com.samsung.android.sm.ui.cycleswitch.CycleSwitchActivity"),
        )),
        OemDeepLink(arrayOf("meizu"), arrayOf(
            ComponentPair("com.meizu.safe",
                "com.meizu.safe.security.SHOW_APPSEC"),
            ComponentPair("com.meizu.safe",
                "com.meizu.safe.permission.PermissionActivity"),
        )),
        OemDeepLink(arrayOf("asus"), arrayOf(
            ComponentPair("com.asus.mobilemanager",
                "com.asus.mobilemanager.autostart.AutoStartActivity"),
            ComponentPair("com.asus.mobilemanager",
                "com.asus.mobilemanager.powersaver.PowerSaverSettings"),
            ComponentPair("com.asus.mobilemanager",
                "com.asus.mobilemanager.entry.FunctionActivity"),
        )),
        OemDeepLink(arrayOf("lenovo"), arrayOf(
            ComponentPair("com.lenovo.security",
                "com.lenovo.security.purebackground.PureBackgroundActivity"),
            ComponentPair("com.lenovo.safecenter",
                "com.lenovo.safecenter.StartupAppControlActivity"),
        )),
        OemDeepLink(arrayOf("zte"), arrayOf(
            ComponentPair("com.zte.heartyservice",
                "com.zte.heartyservice.autorun.AutoRunManagerActivity"),
            ComponentPair("com.zte.zpass",
                "com.zte.zpass.ui.autorun.AutoRunManagerActivity"),
        )),
        OemDeepLink(arrayOf("htc"), arrayOf(
            ComponentPair("com.htc.cs.pns",
                "com.htc.cs.pns.settings.Preferences"),
            ComponentPair("com.htc.usage",
                "com.htc.usage.ui.PowerUsageActivity"),
        )),
        OemDeepLink(arrayOf("nokia", "hmd global"), arrayOf(
            ComponentPair("com.evenwell.PowerSaver",
                "com.evenwell.PowerSaver.activity.PowerSaverActivity"),
            ComponentPair("com.evenwell.powersaving",
                "com.evenwell.powersaving.PowerSavingActivity"),
        )),
    )

    private val SECURITY_PKG_KEYWORDS = arrayOf(
        "security", "safe", "permission", "protect", "manager",
        "powersaver", "permcenter", "safecenter", "systemmanager"
    )
    private val ACTIVITY_KEYWORD_TIERS = arrayOf(
        arrayOf("autostart", "auto_start", "autorun", "startup", "start_up",
                "chainlaunch", "autolaunch", "bgstartup", "bg_start"),
        arrayOf("launch", "boot", "background", "purebackground"),
        arrayOf("powersaver", "power_saver", "optimize", "battery", "protect"),
    )
    private val TIER_SCORES = intArrayOf(30, 20, 10)
    private const val MIN_ACCEPT_SCORE = 20

    fun isAutoStartNeeded(ctx: Context?): Boolean {
        if (ctx == null) return false
        cachedModifiedRom?.let { return it }
        val result = scanForOemSystemApps(ctx)
        cachedModifiedRom = result
        if (result) Log.i(TAG, "OEM ROM detected")
        return result
    }

    fun requestAutoStart(act: Activity?): AutoStartResult {
        if (act == null) return AutoStartResult.FAILED
        val deepLink = findOemDeepLink(act)
        if (deepLink != null) {
            try {
                act.startActivity(deepLink)
                Log.i(TAG, "opened autostart ${deepLink.component}")
                return AutoStartResult.OPENED_AUTOSTART
            } catch (e: Throwable) {
                Log.w(TAG, "deep-link failed, trying discovery", e)
            }
        }
        val discovered = discoverAutoStartActivity(act)
        if (discovered != null) {
            try {
                act.startActivity(discovered)
                Log.i(TAG, "opened autostart (discovery) ${discovered.component}")
                return AutoStartResult.OPENED_AUTOSTART
            } catch (e: Throwable) {
                Log.w(TAG, "discovery failed, trying app-details", e)
            }
        }
        return openAppDetails(act)
    }

    private fun findOemDeepLink(ctx: Context): Intent? {
        val mfr = Build.MANUFACTURER?.lowercase(Locale.ROOT) ?: return null
        for (entry in OEM_DEEP_LINKS) {
            if (!entry.matchesManufacturer(mfr)) continue
            for (pair in entry.pairs) {
                val i = Intent().apply {
                    component = ComponentName(pair.pkg, pair.cls)
                }
                if (canResolve(ctx, i)) {
                    Log.d(TAG, "resolved deep-link ${pair.pkg}/${pair.cls}")
                    return i
                }
            }
        }
        return null
    }

    private fun discoverAutoStartActivity(ctx: Context): Intent? {
        val pm = ctx.packageManager
        val all: List<PackageInfo> = try {
            @Suppress("DEPRECATION")
            pm.getInstalledPackages(0)
        } catch (e: Throwable) {
            Log.w(TAG, "getInstalledPackages failed", e); return null
        }
        var best: ActivityInfo? = null
        var bestScore = 0
        for (pi in all) {
            val ai = pi.applicationInfo ?: continue
            val flags = ai.flags
            val isSystem = (flags and ApplicationInfo.FLAG_SYSTEM) != 0 ||
                           (flags and ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0
            if (!isSystem) continue
            val pkg = pi.packageName ?: continue
            if (isStockNamespace(pkg)) continue
            val pkgLower = pkg.lowercase(Locale.ROOT)
            val isSecurity = SECURITY_PKG_KEYWORDS.any { pkgLower.contains(it) }
            if (!isSecurity) continue
            try {
                @Suppress("DEPRECATION")
                val info = pm.getPackageInfo(pkg, PackageManager.GET_ACTIVITIES)
                val acts = info.activities ?: continue
                for (ai2 in acts) {
                    if (!ai2.exported) continue
                    val score = scoreActivityRelevance(ai2.name)
                    if (score > bestScore && score >= MIN_ACCEPT_SCORE) {
                        val probe = Intent().apply {
                            component = ComponentName(ai2.packageName, ai2.name)
                        }
                        if (canResolve(ctx, probe)) {
                            bestScore = score; best = ai2
                        }
                    }
                }
            } catch (_: PackageManager.NameNotFoundException) { }
        }
        if (best == null) return null
        Log.d(TAG, "discovered ${best.packageName}/${best.name} (score=$bestScore)")
        return Intent().apply { component = ComponentName(best.packageName, best.name) }
    }

    private fun scoreActivityRelevance(cls: String?): Int {
        if (cls == null) return 0
        val lower = cls.lowercase(Locale.ROOT)
        var score = 0
        for (tier in ACTIVITY_KEYWORD_TIERS.indices) {
            for (kw in ACTIVITY_KEYWORD_TIERS[tier]) {
                if (lower.contains(kw)) score += TIER_SCORES[tier] + kw.length
            }
        }
        return score
    }

    private fun openAppDetails(act: Activity): AutoStartResult {
        return try {
            val i = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
            i.data = Uri.parse("package:${act.packageName}")
            act.startActivity(i)
            Log.w(TAG, "fell back to app-details")
            AutoStartResult.OPENED_APP_DETAILS
        } catch (e: Throwable) {
            Log.w(TAG, "app-details failed, trying battery", e)
            openBatterySettings(act)
        }
    }

    private fun openBatterySettings(act: Activity): AutoStartResult {
        return try {
            act.startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            AutoStartResult.OPENED_APP_DETAILS
        } catch (_: Throwable) {
            try {
                act.startActivity(Intent(Settings.ACTION_SETTINGS))
                AutoStartResult.OPENED_APP_DETAILS
            } catch (_: Throwable) {
                AutoStartResult.FAILED
            }
        }
    }

    private fun scanForOemSystemApps(ctx: Context): Boolean {
        val pm = ctx.packageManager
        val all: List<PackageInfo> = try {
            @Suppress("DEPRECATION")
            pm.getInstalledPackages(0)
        } catch (e: Throwable) {
            Log.w(TAG, "getInstalledPackages failed", e); return false
        }
        for (pi in all) {
            val ai = pi.applicationInfo ?: continue
            val flags = ai.flags
            val isSystem = (flags and ApplicationInfo.FLAG_SYSTEM) != 0 ||
                           (flags and ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0
            if (!isSystem) continue
            val pkg = pi.packageName ?: continue
            if (isStockNamespace(pkg)) continue
            return true
        }
        return false
    }

    private fun isStockNamespace(pkg: String): Boolean =
        STOCK_NAMESPACES.any { pkg.startsWith(it) }

    private fun canResolve(ctx: Context, i: Intent): Boolean = try {
        ctx.packageManager.resolveActivity(i, 0) != null
    } catch (_: Throwable) { false }
}