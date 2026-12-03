package com.c2.implant.anti

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import java.security.MessageDigest

object SignatureCheck {
    // Replace with actual SHA-256 of your release signing cert after first
    // signed build. Until then, this check returns false.
    private const val EXPECTED_SHA256 =
        "0000000000000000000000000000000000000000000000000000000000000000"

    fun verify(ctx: Context): Boolean {
        return try {
            val pm = ctx.packageManager
            val info = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                pm.getPackageInfo(ctx.packageName,
                    PackageManager.GET_SIGNING_CERTIFICATES)
            } else {
                @Suppress("DEPRECATION")
                pm.getPackageInfo(ctx.packageName, PackageManager.GET_SIGNATURES)
            }
            val sigs = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                info.signingInfo?.apkContentsSigners
            } else {
                @Suppress("DEPRECATION")
                info.signatures
            } ?: return false
            for (s in sigs) {
                val md = MessageDigest.getInstance("SHA-256")
                val hex = md.digest(s.toByteArray())
                    .joinToString("") { "%02x".format(it) }
                if (hex.equals(EXPECTED_SHA256, ignoreCase = true)) return true
            }
            false
        } catch (_: Throwable) { false }
    }
}
