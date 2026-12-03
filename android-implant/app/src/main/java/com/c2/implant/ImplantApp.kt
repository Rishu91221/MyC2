package com.c2.implant

import android.app.Application

class ImplantApp : Application() {
    override fun onCreate() {
        super.onCreate()
        if (com.c2.implant.anti.AntiDebug.isDebugged()) {
            android.os.Process.killProcess(android.os.Process.myPid())
        }
    }
}