package io.github.aspael.paradgma.data

/** Endereço do computador e, se veio do QR Code do painel, a página de pareamento com o código. */
data class Link(val origin: String, val path: String = "/") {
    /** O idioma vai antes do # porque o que vem depois é o código de pareamento. */
    fun url(language: Language?): String {
        if (language == null) return origin + path
        val page = path.substringBefore('#')
        return "$origin$page?language=${language.code}${path.removePrefix(page)}"
    }

    companion object {
        private val PAIR = Regex("""[^#?]*/pair/?#([A-Za-z0-9]{8})""")

        /** null se não for um endereço https válido. Nada além do código de pareamento é aproveitado do caminho. */
        fun parse(text: String): Link? {
            val origin = Address.normalize(text) ?: return null
            val code = PAIR.matchEntire(text.trim())?.groupValues?.get(1) ?: return Link(origin)
            return Link(origin, "/pair/#$code")
        }
    }
}
