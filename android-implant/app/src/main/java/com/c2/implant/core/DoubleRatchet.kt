package com.c2.implant.core

import org.bouncycastle.crypto.agreement.X25519Agreement
import org.bouncycastle.crypto.generators.X25519KeyPairGenerator
import org.bouncycastle.crypto.params.X25519KeyGenerationParameters
import org.bouncycastle.crypto.params.X25519PrivateKeyParameters
import org.bouncycastle.crypto.params.X25519PublicKeyParameters
import java.security.SecureRandom
import java.util.concurrent.ConcurrentHashMap

class DoubleRatchet private constructor(
    var rootKey: ByteArray,
    var sendChain: ByteArray,
    var recvChain: ByteArray,
    var dhSelfPriv: X25519PrivateKeyParameters,
    var dhSelfPub: X25519PublicKeyParameters,
    var dhRemotePub: X25519PublicKeyParameters?,
) {
    var sendSeq = 0
    var recvSeq = 0
    var prevSendSeq = 0
    val skipped = ConcurrentHashMap<String, ByteArray>()

    companion object {
        private val rng = SecureRandom()
        const val MAX_SKIP = 64

        fun init(sharedSecret: ByteArray, remotePub: ByteArray,
                 weAreInitiator: Boolean): DoubleRatchet {
            val gen = X25519KeyPairGenerator()
            gen.init(X25519KeyGenerationParameters(rng))
            val kp = gen.generateKeyPair()
            val selfPriv = kp.private as X25519PrivateKeyParameters
            val selfPub = kp.public as X25519PublicKeyParameters

            val rootKey = CryptoLayer.hkdf(sharedSecret, ByteArray(0),
                "c2-dr-root-v2:init".toByteArray())
            val remote = X25519PublicKeyParameters(remotePub, 0)

            val agr = X25519Agreement()
            agr.init(selfPriv)
            val dhOut = ByteArray(agr.agreementSize)
            agr.calculateAgreement(remote, dhOut, 0)

            val state = DoubleRatchet(rootKey, ByteArray(32), ByteArray(32),
                selfPriv, selfPub, remote)
            if (weAreInitiator) {
                val (rk, ck) = kdfRk(rootKey, dhOut)
                state.rootKey = rk
                state.sendChain = ck
            } else {
                val (rk, ck) = kdfRk(rootKey, dhOut)
                state.rootKey = rk
                state.recvChain = ck
            }
            return state
        }

        private fun kdfRk(rk: ByteArray, dhOut: ByteArray):
                Pair<ByteArray, ByteArray> {
            val out = CryptoLayer.hkdf(dhOut, rk,
                "c2-dr-root-v2".toByteArray(), 64)
            return Pair(out.copyOfRange(0, 32), out.copyOfRange(32, 64))
        }

        private fun kdfCk(ck: ByteArray): Pair<ByteArray, ByteArray> {
            val mk = CryptoLayer.hmac(ck, byteArrayOf(1))
            val newCk = CryptoLayer.hmac(ck, byteArrayOf(2))
            return Pair(newCk, mk)
        }

        private fun kdfMk(mk: ByteArray, dhPub: ByteArray,
                          seq: Int): ByteArray {
            val info = "c2-dr-msg-v2".toByteArray() +
                byteArrayOf((seq shr 24).toByte(), (seq shr 16).toByte(),
                    (seq shr 8).toByte(), seq.toByte())
            return CryptoLayer.hkdf(mk, dhPub, info)
        }
    }

    private fun dhRatchet(remotePub: ByteArray) {
        prevSendSeq = sendSeq
        sendSeq = 0
        recvSeq = 0
        val remote = X25519PublicKeyParameters(remotePub, 0)
        dhRemotePub = remote

        val agr = X25519Agreement()
        agr.init(dhSelfPriv)
        val dhOut = ByteArray(agr.agreementSize)
        agr.calculateAgreement(remote, dhOut, 0)
        val (rk1, rc) = kdfRk(rootKey, dhOut)
        rootKey = rk1
        recvChain = rc

        val gen = X25519KeyPairGenerator()
        gen.init(X25519KeyGenerationParameters(rng))
        val kp = gen.generateKeyPair()
        dhSelfPriv = kp.private as X25519PrivateKeyParameters
        dhSelfPub = kp.public as X25519PublicKeyParameters

        val agr2 = X25519Agreement()
        agr2.init(dhSelfPriv)
        val dhOut2 = ByteArray(agr2.agreementSize)
        agr2.calculateAgreement(remote, dhOut2, 0)
        val (rk2, sc) = kdfRk(rootKey, dhOut2)
        rootKey = rk2
        sendChain = sc
    }

    private fun skipMessageKeys(untilSeq: Int) {
        if (recvSeq + MAX_SKIP < untilSeq)
            throw IllegalStateException("too many skips")
        if (recvChain.contentEquals(ByteArray(32))) return
        while (recvSeq < untilSeq) {
            val (nck, mk) = kdfCk(recvChain)
            recvChain = nck
            val key = (dhRemotePub?.encoded?.let { CryptoLayer.hex(it) }
                ?: "") + ":" + recvSeq
            skipped[key] = mk
            recvSeq++
        }
    }

    fun encrypt(plaintext: ByteArray,
                aad: ByteArray = ByteArray(0)): String {
        if (sendChain.contentEquals(ByteArray(32)))
            throw IllegalStateException("no send chain")
        val (nck, mk) = kdfCk(sendChain)
        sendChain = nck
        val key = kdfMk(mk, dhSelfPub.encoded, sendSeq)
        val fullAad = dhSelfPub.encoded + aad
        val ct = CryptoLayer.aesGcmEncrypt(key, plaintext, fullAad)

        val head = byteArrayOf(3, 3, 1,
            (sendSeq shr 24).toByte(), (sendSeq shr 16).toByte(),
            (sendSeq shr 8).toByte(), sendSeq.toByte())
        val token = head + dhSelfPub.encoded + ct
        sendSeq++
        return CryptoLayer.b64(token)
    }

    fun decrypt(tokenB64: String,
                aad: ByteArray = ByteArray(0)): ByteArray? {
        return try {
            val raw = CryptoLayer.b64d(tokenB64)
            if (raw.size < 7 + 32 + 12 + 16) return null
            val wireV = raw[0].toInt()
            val alg = raw[1].toInt()
            if (wireV != 3 || alg != 3) return null
            val seq = ((raw[3].toInt() and 0xff) shl 24) or
                ((raw[4].toInt() and 0xff) shl 16) or
                ((raw[5].toInt() and 0xff) shl 8) or
                (raw[6].toInt() and 0xff)
            val dhPub = raw.copyOfRange(7, 7 + 32)
            val ct = raw.copyOfRange(7 + 32, raw.size)

            val skipKey = CryptoLayer.hex(dhPub) + ":" + seq
            skipped.remove(skipKey)?.let { mk ->
                val key = kdfMk(mk, dhPub, seq)
                return CryptoLayer.aesGcmDecrypt(key, ct, dhPub + aad)
            }

            val remote = X25519PublicKeyParameters(dhPub, 0)
            if (dhRemotePub == null ||
                !dhRemotePub!!.encoded.contentEquals(dhPub)) {
                skipMessageKeys(recvSeq)
                dhRatchet(dhPub)
            }
            if (seq < recvSeq) return null
            skipMessageKeys(seq)
            val (nck, mk) = kdfCk(recvChain)
            recvChain = nck
            recvSeq = seq + 1
            val key = kdfMk(mk, dhPub, seq)
            CryptoLayer.aesGcmDecrypt(key, ct, dhPub + aad)
        } catch (_: Exception) { null }
    }
}
