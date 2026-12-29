package io.github.aspael.paradgma.data

import io.github.aspael.paradgma.BuildConfig
import java.io.File

/** Tudo o que o app busca fora do aparelho. Os testes trocam por uma versão sem rede. */
interface Network {
    suspend fun checkHealth(origin: String, vpnActive: Boolean): Health

    suspend fun findUpdate(): Release?

    suspend fun download(release: Release, target: File, onProgress: (percent: Int) -> Unit)
}

object RealNetwork : Network {
    override suspend fun checkHealth(origin: String, vpnActive: Boolean) = Health.check(origin, vpnActive)

    override suspend fun findUpdate() = Release.findNewerThan(BuildConfig.VERSION_CODE)

    override suspend fun download(release: Release, target: File, onProgress: (percent: Int) -> Unit) =
        release.download(target, onProgress)
}
