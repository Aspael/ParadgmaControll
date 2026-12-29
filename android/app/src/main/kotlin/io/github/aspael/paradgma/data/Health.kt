package io.github.aspael.paradgma.data

import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.cert.CertificateException
import javax.net.ssl.SSLHandshakeException
import javax.net.ssl.SSLPeerUnverifiedException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONException
import org.json.JSONObject

/** Resultado do teste de verdade do endereço: GET /api/health, com o certificado conferido pelo Android. */
enum class Health {
    OK, VPN_OFF, UNREACHABLE, BAD_CERTIFICATE, SERVER_STOPPED, NOT_PARADGMA;

    companion object {
        private const val TIMEOUT_MS = 8000
        private const val MAX_BODY = 4096

        suspend fun check(origin: String, vpnActive: Boolean): Health = withContext(Dispatchers.IO) {
            try {
                val connection = URL("$origin/api/health").openConnection() as HttpURLConnection
                try {
                    connection.connectTimeout = TIMEOUT_MS
                    connection.readTimeout = TIMEOUT_MS
                    connection.instanceFollowRedirects = false
                    connection.useCaches = false
                    val code = connection.responseCode
                    fromResponse(code, if (code == 200) connection.inputStream.use(::read) else "")
                } finally {
                    connection.disconnect()
                }
            } catch (e: IOException) {
                fromError(e, vpnActive)
            }
        }

        fun fromResponse(code: Int, body: String): Health = when (code) {
            200 -> if (isParadgma(body)) OK else NOT_PARADGMA
            // O Tailscale ou o Caddy respondeu, mas não há nada atrás dele.
            502, 503, 504 -> SERVER_STOPPED
            else -> NOT_PARADGMA
        }

        fun fromError(error: IOException, vpnActive: Boolean): Health {
            val badCertificate = generateSequence<Throwable>(error) { it.cause }
                .any { it is CertificateException || it is SSLHandshakeException || it is SSLPeerUnverifiedException }
            return when {
                badCertificate -> BAD_CERTIFICATE
                // Nome não encontrado, tempo esgotado, conexão recusada: sem VPN, ela é a causa mais provável.
                vpnActive -> UNREACHABLE
                else -> VPN_OFF
            }
        }

        private fun isParadgma(body: String): Boolean = try {
            JSONObject(body).run { optString("status") == "ok" && has("version") }
        } catch (_: JSONException) {
            false
        }

        private fun read(input: InputStream): String {
            val body = ByteArray(MAX_BODY)
            var size = 0
            while (size < MAX_BODY) {
                val n = input.read(body, size, MAX_BODY - size)
                if (n == -1) break
                size += n
            }
            return String(body, 0, size)
        }
    }
}
