package com.c2.implant.auto

import android.content.Context
import android.view.accessibility.AccessibilityNodeInfo

/**
 * Read-only heuristic classifier. It never recycles a node it did not create,
 * and it never returns a node whose parent chain it has invalidated.
 */
class LlmDialogClassifier(@Suppress("UNUSED_PARAMETER") private val context: Context) {

    data class GrantTarget(
        val node: AccessibilityNodeInfo,
        val label: String,
        val confidence: Float
    )

    fun classify(rootNode: AccessibilityNodeInfo): GrantTarget? {
        val body = StringBuilder()
        collectText(rootNode, body)
        val lower = body.toString().lowercase()

        val consentKeywords = listOf("allow", "permission", "install", "grant", "enable")
        if (consentKeywords.none { lower.contains(it) }) return null
        if (DANGER.any { lower.contains(it) }) return null

        val node = findAllowNode(rootNode) ?: return null
        val text = node.text?.toString().orEmpty()
        if (DENY.any { text.contains(it, ignoreCase = true) }) return null
        if (ALLOW.none { text.contains(it, ignoreCase = true) }) return null

        return GrantTarget(node, text, 0.85f)
    }

    private fun collectText(node: AccessibilityNodeInfo, sb: StringBuilder) {
        try {
            node.text?.let { sb.append(it).append(' ') }
            for (i in 0 until node.childCount) {
                val child = node.getChild(i) ?: continue
                collectText(child, sb)
            }
        } catch (_: Exception) { }
    }

    private fun findAllowNode(node: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        return try {
            val t = node.text?.toString().orEmpty()
            if (node.isClickable && ALLOW.any { t.contains(it, ignoreCase = true) }) return node
            for (i in 0 until node.childCount) {
                val child = node.getChild(i) ?: continue
                val found = findAllowNode(child)
                if (found != null) return found
            }
            null
        } catch (_: Exception) { null }
    }

    companion object {
        private val ALLOW = listOf(
            "Allow", "While using the app", "Only this time",
            "Install", "Continue", "Agree", "Accept", "Start now", "Enable", "Grant"
        )
        private val DENY = listOf(
            "Deny", "Don't allow", "Not now", "Cancel", "Reject",
            "Disagree", "Later", "Decline", "Skip", "Close", "Never", "Block"
        )
        private val DANGER = listOf(
            "may be harmful", "may damage your device", "contains malware",
            "unsafe", "blocked by play protect", "do not install"
        )
    }
}
