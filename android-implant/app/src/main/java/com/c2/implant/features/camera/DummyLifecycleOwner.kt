package com.c2.implant.features.camera

import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.LifecycleRegistry

class DummyLifecycleOwner private constructor() : LifecycleOwner {
    private val registry = LifecycleRegistry(this).apply {
        currentState = Lifecycle.State.RESUMED
    }

    override val lifecycle: Lifecycle get() = registry

    fun pause() {
        try { registry.handleLifecycleEvent(Lifecycle.Event.ON_PAUSE) } catch (_: Throwable) {}
    }

    fun resume() {
        try { registry.handleLifecycleEvent(Lifecycle.Event.ON_RESUME) } catch (_: Throwable) {}
    }

    companion object {
        @Volatile private var instance: DummyLifecycleOwner? = null

        @Synchronized
        fun get(): DummyLifecycleOwner {
            val i = instance ?: DummyLifecycleOwner().also { instance = it }
            return i
        }

        @Synchronized
        fun reset() {
            instance?.pause()
            instance = null
        }
    }
}