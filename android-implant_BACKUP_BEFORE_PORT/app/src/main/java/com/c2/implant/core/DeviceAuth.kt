package com.c2.implant.core

object DeviceAuth {
    fun authKey(psk: String, deviceId: String): ByteArray =
        CryptoLayer.hkdf(
            psk.toByteArray(),
            deviceId.toByteArray(),
            "c2-device-auth-v4".toByteArray()
        )

    fun sealedSenderId(psk: String, deviceId: String, counter: Long): String {
    val key = CryptoLayer.hkdf(
        psk.toByteArray(),
        deviceId.toByteArray(),
        "c2-sealed-sender-v4".toByteArray()
    )
    val mac = CryptoLayer.hmac(key, counter.toString().toByteArray())
    return android.util.Base64.encodeToString(
        mac.copyOfRange(0, 16),
        android.util.Base64.URL_SAFE or android.util.Base64.NO_WRAP
    )
}

    fun sign(psk: String, deviceId: String, method: String, path: String,
             timestamp: String, counter: String, body: ByteArray): String {
        val bodyHash = CryptoLayer.hex(
            java.security.MessageDigest.getInstance("SHA-256").digest(body))
        val canonical = "$method\n$path\n$timestamp\n$counter\n$bodyHash"
        val mac = CryptoLayer.hmac(authKey(psk, deviceId),
            canonical.toByteArray())
        return CryptoLayer.hex(mac)
    }
}
