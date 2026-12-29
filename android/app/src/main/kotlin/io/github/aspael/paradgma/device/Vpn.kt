package io.github.aspael.paradgma.device

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities

/** Há uma VPN ligada no celular? Serve só para explicar melhor uma falha. */
fun Context.isVpnActive(): Boolean {
    val manager = getSystemService(ConnectivityManager::class.java)
    @Suppress("DEPRECATION") // a alternativa só avisa de mudanças, e aqui basta o estado de agora
    return manager.allNetworks.any {
        manager.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true
    }
}
