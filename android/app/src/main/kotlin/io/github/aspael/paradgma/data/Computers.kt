package io.github.aspael.paradgma.data

import android.content.Context
import androidx.core.content.edit

/** Endereços salvos neste aparelho, na ordem em que foram adicionados. */
class Computers(context: Context) {
    private val prefs = context.getSharedPreferences("computers", Context.MODE_PRIVATE)

    fun all(): List<String> = prefs.getString(KEY, "").orEmpty().split("\n").filter(String::isNotEmpty)

    fun add(origin: String) = save((all() + origin).distinct())

    fun remove(origin: String) = save(all() - origin)

    private fun save(origins: List<String>) = prefs.edit { putString(KEY, origins.joinToString("\n")) }

    private companion object {
        const val KEY = "origins"
    }
}
