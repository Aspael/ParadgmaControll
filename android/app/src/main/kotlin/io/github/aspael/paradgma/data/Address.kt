package io.github.aspael.paradgma.data

import java.net.URI
import java.net.URISyntaxException

/** O que a pessoa digitou vira só a origem: https://meu-pc.tailXXXX.ts.net */
object Address {
    private const val SCHEME = "https://"

    /** Origem sem barra no fim, ou null se não for um endereço https válido. */
    fun normalize(typed: String): String? {
        val text = typed.trim().ifEmpty { return null }
        val uri = try {
            URI(if ("://" in text) text else SCHEME + text)
        } catch (_: URISyntaxException) {
            return null
        }
        val host = uri.host ?: return null
        // Sem https o cookie da sessão não é salvo e o TWA não abre.
        if (!uri.scheme.equals("https", ignoreCase = true) || uri.rawUserInfo != null) return null
        // O nome curto (meu-pc) não tem certificado.
        if ("." !in host || uri.port == 0 || uri.port > 65535) return null
        val port = if (uri.port == -1 || uri.port == 443) "" else ":${uri.port}"
        return SCHEME + host.lowercase() + port
    }

    fun label(origin: String): String = origin.removePrefix(SCHEME)
}
