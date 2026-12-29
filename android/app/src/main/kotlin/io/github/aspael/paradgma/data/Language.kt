package io.github.aspael.paradgma.data

import android.content.Context
import androidx.annotation.DrawableRes
import androidx.core.content.edit
import io.github.aspael.paradgma.R

/** Os idiomas do app, os mesmos da interface web (app/src/lib/i18n.ts). */
enum class Language(val code: String, val label: String, @DrawableRes val flag: Int) {
    PORTUGUESE("pt", "Português", R.drawable.flag_br),
    ENGLISH("en", "English", R.drawable.flag_us),
    SPANISH("es", "Español", R.drawable.flag_es),
    ;

    fun save(context: Context) = prefs(context).edit { putString(KEY, code) }

    companion object {
        private const val KEY = "language"

        /** null = a pessoa não escolheu: vale o idioma do celular. */
        fun chosen(context: Context): Language? = of(prefs(context).getString(KEY, null))

        fun of(code: String?): Language? = entries.find { it.code == code }

        private fun prefs(context: Context) = context.getSharedPreferences("settings", Context.MODE_PRIVATE)
    }
}
