package io.github.aspael.paradgma.ui

import androidx.annotation.StringRes
import io.github.aspael.paradgma.R
import io.github.aspael.paradgma.data.Health
import io.github.aspael.paradgma.data.Release

data class MainState(
    val computers: List<String>,
    val adding: Boolean = false,
    /** O campo pede o domínio da VPS, e não o endereço do Tailscale. */
    val vps: Boolean = false,
    val testing: Boolean = false,
    /** Outro app compartilhou algo, que espera um computador. */
    val sharing: Boolean = false,
    val message: Message? = null,
    val update: Release? = null,
    /** Porcentagem baixada da atualização, ou null se não está baixando. */
    val downloading: Int? = null,
) {
    val showForm: Boolean get() = adding || computers.isEmpty()
}

enum class Message(@StringRes val title: Int, @StringRes val text: Int) {
    INVALID_ADDRESS(R.string.invalid_title, R.string.invalid_text),
    INVALID_VPS(R.string.invalid_title, R.string.vps_invalid),
    VPN_OFF(R.string.vpn_title, R.string.vpn_text),
    UNREACHABLE(R.string.unreachable_title, R.string.unreachable_text),
    BAD_CERTIFICATE(R.string.certificate_title, R.string.certificate_text),
    SERVER_STOPPED(R.string.stopped_title, R.string.stopped_text),
    NOT_PARADGMA(R.string.other_title, R.string.other_text),
    SCAN_FAILED(R.string.scan_title, R.string.scan_text),
    SCANNER_DOWNLOADING(R.string.scan_title, R.string.scan_wait),
    OTHER_CODE(R.string.scan_other_title, R.string.scan_other_text),
    UPDATE_FAILED(R.string.update_failed_title, R.string.update_failed_text),
    ;

    companion object {
        /** null = deu certo. */
        fun of(health: Health): Message? = when (health) {
            Health.OK -> null
            Health.VPN_OFF -> VPN_OFF
            Health.UNREACHABLE -> UNREACHABLE
            Health.BAD_CERTIFICATE -> BAD_CERTIFICATE
            Health.SERVER_STOPPED -> SERVER_STOPPED
            Health.NOT_PARADGMA -> NOT_PARADGMA
        }
    }
}
