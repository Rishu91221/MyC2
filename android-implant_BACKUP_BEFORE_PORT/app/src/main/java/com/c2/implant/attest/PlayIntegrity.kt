package com.c2.implant.attest

import android.content.Context
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

object PlayIntegrity {
    suspend fun getToken(ctx: Context, nonce: String): String? =
        suspendCancellableCoroutine { cont ->
            try {
                val mgr = com.google.android.play.core.integrity
                    .IntegrityManagerFactory.create(ctx)
                val req = com.google.android.play.core.integrity
                    .IntegrityTokenRequest.builder()
                    .setNonce(nonce)
                    .build()
                mgr.requestIntegrityToken(req)
                    .addOnSuccessListener { resp ->
                        cont.resume(resp.token())
                    }
                    .addOnFailureListener {
                        cont.resume(null)
                    }
            } catch (t: Throwable) {
                cont.resume(null)
            }
        }
}
