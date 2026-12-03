package com.c2.implant.core

class RouteDeriver(routeSeedB64: String) {
    private val seed = CryptoLayer.b64d(routeSeedB64)

    fun route(logical: String): String {
        val h = CryptoLayer.hex(CryptoLayer.hmac(seed,
            logical.toByteArray()))
        return "/" + h.substring(0, 24)
    }

    fun header(logical: String): String {
        val h = CryptoLayer.hex(CryptoLayer.hmac(seed,
            ("hdr:" + logical).toByteArray()))
        return "X-" + h.substring(0, 16).uppercase()
    }
}
