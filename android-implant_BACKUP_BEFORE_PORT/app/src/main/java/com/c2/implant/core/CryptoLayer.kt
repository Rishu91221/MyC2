package com.c2.implant.core

import org.bouncycastle.crypto.digests.SHA256Digest
import org.bouncycastle.crypto.generators.HKDFBytesGenerator
import org.bouncycastle.crypto.macs.HMac
import org.bouncycastle.crypto.params.HKDFParameters
import org.bouncycastle.crypto.params.KeyParameter
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec
import android.util.Base64

object CryptoLayer {
    private val rng = SecureRandom()
    const val NONCE_LEN = 12
    const val TAG_BITS = 128

    fun hkdf(ikm: ByteArray, salt: ByteArray, info: ByteArray,
             len: Int = 32): ByteArray {
        val gen = HKDFBytesGenerator(SHA256Digest())
        gen.init(HKDFParameters(ikm, salt, info))
        val out = ByteArray(len)
        gen.generateBytes(out, 0, len)
        return out
    }

    fun hmac(key: ByteArray, data: ByteArray): ByteArray {
        val mac = HMac(SHA256Digest())
        mac.init(KeyParameter(key))
        mac.update(data, 0, data.size)
        val out = ByteArray(mac.macSize)
        mac.doFinal(out, 0)
        return out
    }

    /**
     * Generates a random nonce and returns nonce || ct || tag.
     * Use aesGcmDecrypt(key, blob, aad) to reverse.
     */
    fun aesGcmEncrypt(key: ByteArray, plaintext: ByteArray,
                      aad: ByteArray): ByteArray {
        val nonce = ByteArray(NONCE_LEN).also { rng.nextBytes(it) }
        val ct = aesGcmEncryptWithNonce(key, plaintext, nonce, aad)
        return nonce + ct
    }

    /**
     * Encrypts with an explicit nonce. Returns ct || tag (no nonce prefix).
     */
    fun aesGcmEncryptWithNonce(key: ByteArray, plaintext: ByteArray,
                               nonce: ByteArray, aad: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE,
            SecretKeySpec(key, "AES"),
            GCMParameterSpec(TAG_BITS, nonce))
        cipher.updateAAD(aad)
        return cipher.doFinal(plaintext)
    }

    /**
     * Decrypts nonce || ct || tag (as produced by aesGcmEncrypt).
     * Returns null on failure.
     */
    fun aesGcmDecrypt(key: ByteArray, blob: ByteArray,
                      aad: ByteArray): ByteArray? {
        return try {
            val nonce = blob.copyOfRange(0, NONCE_LEN)
            val ct = blob.copyOfRange(NONCE_LEN, blob.size)
            aesGcmDecryptWithNonce(key, ct, nonce, aad)
        } catch (_: Exception) { null }
    }

    /**
     * Decrypts ct || tag with an explicit nonce.
     * Returns null on failure.
     */
       fun aesGcmDecryptWithNonce(key: ByteArray, ct: ByteArray,
                               nonce: ByteArray, aad: ByteArray): ByteArray? {
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE,
                SecretKeySpec(key, "AES"),
                GCMParameterSpec(TAG_BITS, nonce))
            cipher.updateAAD(aad)
            cipher.doFinal(ct)
        } catch (t: Throwable) {
            android.util.Log.w("dr-init",
                "gcm fail: ${t.javaClass.simpleName}: ${t.message} " +
                "keyLen=${key.size} ctLen=${ct.size} nonceLen=${nonce.size} aadLen=${aad.size}")
            null
        }
    }

    fun b64(bytes: ByteArray): String =
        Base64.encodeToString(bytes, Base64.NO_WRAP)
    fun b64d(s: String): ByteArray =
        Base64.decode(s, Base64.NO_WRAP)
    fun b64url(bytes: ByteArray): String =
        Base64.encodeToString(bytes,
            Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING)
    fun b64urld(s: String): ByteArray =
        Base64.decode(s,
            Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING)
    fun hex(bytes: ByteArray): String =
        bytes.joinToString("") { "%02x".format(it) }

    fun ctEq(a: ByteArray, b: ByteArray): Boolean {
        if (a.size != b.size) return false
        var r = 0
        for (i in a.indices) r = r or (a[i].toInt() xor b[i].toInt())
        return r == 0
    }
}