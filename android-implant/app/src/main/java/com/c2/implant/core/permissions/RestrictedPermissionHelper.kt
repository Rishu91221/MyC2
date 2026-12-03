package com.c2.implant.core.permissions

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.content.pm.PermissionInfo
import android.net.Uri
import android.provider.Settings
import android.util.Log
import androidx.core.app.ActivityCompat

object RestrictedPermissionHelper {
    private const val TAG = "RestrictedPerm"

    fun hasRestrictedPerms(act: Activity?): Boolean = getRestrictedPerms(act).isNotEmpty()

    fun getRestrictedPerms(act: Activity?): List<String> {
        if (act == null) return emptyList()
        val declared = getDeclaredPermissions(act) ?: return emptyList()
        if (declared.isEmpty()) return emptyList()
        val out = mutableListOf<String>()
        for (perm in declared) {
            if (perm == null) continue
            if (!isDangerousPermission(act, perm)) continue
            if (isDeniedAndNoRationale(act, perm)) {
                out += getPermissionLabel(act, perm)
            }
        }
        if (out.isNotEmpty()) Log.i(TAG, "restricted: $out")
        return out
    }

    private fun getDeclaredPermissions(ctx: Context): Array<String>? = try {
        @Suppress("DEPRECATION")
        val info: PackageInfo = ctx.packageManager.getPackageInfo(
            ctx.packageName, PackageManager.GET_PERMISSIONS)
        info.requestedPermissions
    } catch (e: PackageManager.NameNotFoundException) {
        Log.w(TAG, "pkg info failed", e); null
    } catch (e: Throwable) { null }

    private fun isDangerousPermission(ctx: Context, perm: String): Boolean = try {
        val info = ctx.packageManager.getPermissionInfo(perm, 0)
        val base = info.protectionLevel and PermissionInfo.PROTECTION_MASK_BASE
        base == PermissionInfo.PROTECTION_DANGEROUS
    } catch (_: PackageManager.NameNotFoundException) { false }
      catch (_: Throwable) { false }

    private fun isDeniedAndNoRationale(act: Activity, perm: String): Boolean = try {
        val state = act.checkSelfPermission(perm)
        if (state == PackageManager.PERMISSION_GRANTED) false
        else !ActivityCompat.shouldShowRequestPermissionRationale(act, perm)
    } catch (_: Throwable) { false }

    private fun getPermissionLabel(ctx: Context, perm: String): String = try {
        val info = ctx.packageManager.getPermissionInfo(perm, 0)
        val label = info.loadLabel(ctx.packageManager)
        if (label != null && label.isNotEmpty()) label.toString()
        else perm.substringAfterLast('.')
    } catch (_: Throwable) { perm.substringAfterLast('.') }

    fun openAppSettingsForRestricted(act: Activity?): Boolean {
        if (act == null) return false
        return try {
            val i = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
            i.data = Uri.parse("package:${act.packageName}")
            act.startActivity(i)
            Log.i(TAG, "opened app settings")
            true
        } catch (e: Throwable) {
            Log.w(TAG, "failed to open app settings", e); false
        }
    }

    fun getRestrictedMessage(act: Activity?): String? {
        val perms = getRestrictedPerms(act)
        if (perms.isEmpty()) return null
        return perms.joinToString(", ") + " \u2014 tap to allow restricted settings"
    }
}