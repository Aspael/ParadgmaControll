package io.github.aspael.paradgma.data

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONException
import org.json.JSONObject

/**
 * Um APK mais novo que este, publicado no GitHub. Só lê a versão, sem enviar nada do aparelho.
 * Quem instala é o Android, que recusa um APK assinado com outra chave.
 */
data class Release(val version: String, val url: String, val sha256: String) {

    /** O arquivo só fica se a soma for a que o GitHub informou. */
    suspend fun download(target: File, onProgress: (percent: Int) -> Unit): Unit = withContext(Dispatchers.IO) {
        target.parentFile?.mkdirs()
        var good = false
        try {
            get(url) { input, total ->
                val sum = target.outputStream().use { output ->
                    copy(input, output, MAX_APK) { done -> if (total > 0) onProgress((100L * done / total).toInt()) }
                }
                if (sum != sha256) throw IOException("soma diferente")
            }
            good = true
        } finally {
            if (!good) target.delete()
        }
    }

    companion object {
        private const val LATEST = "https://api.github.com/repos/Aspael/ParadgmaControll/releases/latest"
        private const val DOWNLOADS = "https://github.com/Aspael/ParadgmaControll/releases/download/"
        private const val TIMEOUT_MS = 15000
        private const val MAX_JSON = 2_000_000
        private const val MAX_APK = 60 * 1024 * 1024
        private val VERSION = Regex("""v?(\d{1,3})\.(\d{1,2})\.(\d{1,2})""")
        private val DIGEST = Regex("sha256:([0-9a-f]{64})")

        /** null = já é a mais nova, ou o último release não tem APK. */
        suspend fun findNewerThan(installed: Int): Release? = withContext(Dispatchers.IO) {
            val json = ByteArrayOutputStream()
            get(LATEST) { input, _ -> copy(input, json, MAX_JSON) }
            try {
                parse(json.toString("UTF-8"), installed)
            } catch (e: JSONException) {
                throw IOException(e)
            }
        }

        fun parse(json: String, installed: Int): Release? {
            val release = JSONObject(json)
            val tag = release.getString("tag_name")
            val (major, minor, patch) = VERSION.matchEntire(tag)?.destructured ?: return null
            // A mesma conta do versionCode em app/build.gradle.kts.
            if (major.toInt() * 10000 + minor.toInt() * 100 + patch.toInt() <= installed) return null
            val assets = release.getJSONArray("assets")
            return (0 until assets.length()).map(assets::getJSONObject).firstNotNullOfOrNull { asset ->
                val url = asset.optString("browser_download_url")
                val sum = DIGEST.matchEntire(asset.optString("digest"))?.groupValues?.get(1)
                val trusted = asset.optString("name").endsWith(".apk") && url.startsWith(DOWNLOADS)
                if (trusted && sum != null) Release(tag.removePrefix("v"), url, sum) else null
            }
        }

        /** Copia até o limite e devolve o SHA-256. */
        fun copy(input: InputStream, output: OutputStream, limit: Int, onBytes: (total: Int) -> Unit = {}): String {
            val digest = MessageDigest.getInstance("SHA-256")
            val buffer = ByteArray(64 * 1024)
            var total = 0
            while (true) {
                val n = input.read(buffer)
                if (n == -1) break
                total += n
                if (total > limit) throw IOException("grande demais")
                digest.update(buffer, 0, n)
                output.write(buffer, 0, n)
                onBytes(total)
            }
            return digest.digest().joinToString("") { "%02x".format(it) }
        }

        private fun get(url: String, read: (input: InputStream, total: Int) -> Unit) {
            val connection = URL(url).openConnection() as HttpURLConnection
            try {
                connection.connectTimeout = TIMEOUT_MS
                connection.readTimeout = TIMEOUT_MS
                connection.setRequestProperty("User-Agent", "Paradgma")
                if (connection.responseCode != 200) throw IOException("HTTP ${connection.responseCode}")
                connection.inputStream.use { read(it, connection.contentLength) }
            } finally {
                connection.disconnect()
            }
        }
    }
}
