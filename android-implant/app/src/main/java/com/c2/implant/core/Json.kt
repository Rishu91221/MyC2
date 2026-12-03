package com.c2.implant.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull

object J {
    val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
    }

    fun obj(): JsonObjectBuilder = JsonObjectBuilder()

    fun parse(s: String): JsonObject =
        json.parseToJsonElement(s).jsonObject

    fun str(o: JsonObject, key: String): String? =
        try { o[key]?.jsonPrimitive?.contentOrNull } catch (_: Throwable) { null }

    fun long(o: JsonObject, key: String): Long? =
        try { o[key]?.jsonPrimitive?.longOrNull } catch (_: Throwable) { null }

    fun int(o: JsonObject, key: String): Int? =
        try { o[key]?.jsonPrimitive?.intOrNull } catch (_: Throwable) { null }

    fun double(o: JsonObject, key: String): Double? =
        try { o[key]?.jsonPrimitive?.doubleOrNull } catch (_: Throwable) { null }

    fun bool(o: JsonObject, key: String): Boolean? =
        try { o[key]?.jsonPrimitive?.booleanOrNull } catch (_: Throwable) { null }

    fun arr(o: JsonObject, key: String): List<JsonObject>? =
        try {
            o[key]?.jsonArray?.mapNotNull { it as? JsonObject }
        } catch (_: Throwable) { null }

    class JsonObjectBuilder {
        private val backing = LinkedHashMap<String, JsonElement>()

        fun put(k: String, v: String): JsonObjectBuilder {
            backing[k] = JsonPrimitive(v)
            return this
        }

        fun put(k: String, v: Int): JsonObjectBuilder {
            backing[k] = JsonPrimitive(v)
            return this
        }

        fun put(k: String, v: Long): JsonObjectBuilder {
            backing[k] = JsonPrimitive(v)
            return this
        }

        fun put(k: String, v: Double): JsonObjectBuilder {
            backing[k] = JsonPrimitive(v)
            return this
        }

        fun put(k: String, v: Float): JsonObjectBuilder {
            backing[k] = JsonPrimitive(v)
            return this
        }

        fun put(k: String, v: Boolean): JsonObjectBuilder {
            backing[k] = JsonPrimitive(v)
            return this
        }

        fun put(k: String, v: JsonElement): JsonObjectBuilder {
            backing[k] = v
            return this
        }

        fun put(k: String, v: JsonObject): JsonObjectBuilder {
            backing[k] = v
            return this
        }

        fun putArray(k: String, v: List<JsonElement>): JsonObjectBuilder {
            backing[k] = JsonArray(v)
            return this
        }

        fun build(): JsonObject = JsonObject(backing)
    }
}