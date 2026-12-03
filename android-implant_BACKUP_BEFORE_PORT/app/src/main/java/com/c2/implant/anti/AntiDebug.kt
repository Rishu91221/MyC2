package com.c2.implant.anti

import android.os.Debug

object AntiDebug {
    fun anyInstrumented(): Boolean {
        return isDebugged() ||
            AntiFrida.detect() ||
            AntiXposed.detect() ||
            AntiMagisk.detect() ||
            AntiPtrace.detect()
    }

    fun isDebugged(): Boolean =
        Debug.isDebuggerConnected() || Debug.waitingForDebugger()
}
