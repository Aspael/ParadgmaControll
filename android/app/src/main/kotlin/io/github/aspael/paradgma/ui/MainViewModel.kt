package io.github.aspael.paradgma.ui

import androidx.browser.trusted.sharing.ShareData
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import io.github.aspael.paradgma.ParadgmaApp
import io.github.aspael.paradgma.data.Address
import io.github.aspael.paradgma.data.Computers
import io.github.aspael.paradgma.data.Link
import io.github.aspael.paradgma.data.Network
import io.github.aspael.paradgma.device.isVpnActive
import java.io.File
import java.io.IOException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** As decisões da tela. Sobrevive a girar o celular; o que está em [saved], também ao sistema fechar o app. */
class MainViewModel(
    private val computers: Computers,
    private val network: Network,
    private val vpnActive: () -> Boolean,
    private val updateFile: File,
    private val saved: SavedStateHandle,
) : ViewModel() {

    /** O que só a Activity pode fazer. */
    sealed interface Event {
        data class Open(val link: Link, val shared: ShareData?) : Event
        data class Install(val file: File) : Event
    }

    private val _state = MutableStateFlow(MainState(computers.all(), adding = saved[ADDING] ?: false, vps = saved[VPS] ?: false))
    val state: StateFlow<MainState> = _state.asStateFlow()

    private val _events = Channel<Event>(Channel.BUFFERED)
    val events: Flow<Event> = _events.receiveAsFlow()

    /** Fora do [state] porque o campo de texto precisa do valor na mesma hora em que a pessoa digita. */
    var address by mutableStateOf(saved[ADDRESS] ?: "")
        private set

    private var started = false
    private var scanned: Link? = null // do QR Code ou de um link: guarda o código de pareamento
    private var shared: ShareData? = null // o que outro app compartilhou, até ser entregue

    init {
        lookForUpdate()
    }

    /** Aberto por um compartilhamento ou por um link: segue sozinho quando não há dúvida de para onde ir. */
    fun start(shared: ShareData?, link: Link?) {
        if (started) return
        started = true
        // Só existe se o sistema fechou o app em segundo plano: aí não conecta de novo sozinho.
        val waiting: Boolean? = saved[SHARING]
        share(shared.takeIf { waiting != false })
        if (waiting != null) return

        val origins = computers.all()
        when {
            shared != null -> origins.singleOrNull()?.let { connect(Link(it)) }
            link == null -> Unit
            // Qualquer app pode mandar um link: um computador novo só conecta se a pessoa tocar em Conectar.
            link.origin in origins -> connect(link)
            else -> fill(link)
        }
    }

    // --- Conectar -------------------------------------------------------------------------

    fun type(text: String) {
        address = text
        saved[ADDRESS] = text
    }

    fun connectTyped() {
        val link = Link.parse(address) ?: return show(if (_state.value.vps) Message.INVALID_VPS else Message.INVALID_ADDRESS)
        // O campo mostra só o endereço: o código do QR Code continua valendo se ele não mudou.
        connect(scanned?.takeIf { it.origin == link.origin } ?: link)
    }

    fun connect(link: Link) {
        if (_state.value.testing) return
        _state.update { it.copy(testing = true, message = null) }
        viewModelScope.launch {
            val message = Message.of(network.checkHealth(link.origin, vpnActive()))
            _state.update { it.copy(testing = false, message = message) }
            if (message == null) open(link)
        }
    }

    private fun open(link: Link) {
        computers.add(link.origin)
        scanned = null
        type("")
        useVps(false)
        add(false)
        _events.trySend(Event.Open(link, shared))
        share(null)
    }

    fun scanned(text: String?) {
        val link = text?.let(Link::parse) ?: return show(Message.OTHER_CODE)
        fill(link)
        connect(link)
    }

    private fun fill(link: Link) {
        scanned = link
        type(Address.label(link.origin))
        add(true)
    }

    // --- Lista ----------------------------------------------------------------------------

    /** Mostra ou esconde o campo de endereço. */
    fun add(adding: Boolean) {
        saved[ADDING] = adding
        _state.update { it.copy(computers = computers.all(), adding = adding, message = null) }
    }

    /** Troca o campo entre o endereço do Tailscale e o domínio da VPS. A conexão é a mesma. */
    fun useVps(vps: Boolean) {
        saved[VPS] = vps
        _state.update { it.copy(vps = vps, message = null) }
    }

    fun remove(origin: String) {
        computers.remove(origin)
        _state.update { it.copy(computers = computers.all(), message = null) }
    }

    fun show(message: Message?) = _state.update { it.copy(message = message) }

    private fun share(data: ShareData?) {
        shared = data
        saved[SHARING] = data != null
        _state.update { it.copy(sharing = data != null) }
    }

    // --- Atualização do app ---------------------------------------------------------------

    private fun lookForUpdate() = viewModelScope.launch {
        try {
            val found = network.findUpdate()
            _state.update { it.copy(update = found) }
        } catch (_: IOException) {
            // Sem internet: procura de novo na próxima vez que o app abrir.
        }
    }

    fun downloadUpdate() {
        val release = _state.value.update ?: return
        if (_state.value.downloading != null) return
        _state.update { it.copy(downloading = 0, message = null) }
        viewModelScope.launch {
            try {
                network.download(release, updateFile) { percent -> _state.update { it.copy(downloading = percent) } }
                _events.send(Event.Install(updateFile))
            } catch (_: IOException) {
                show(Message.UPDATE_FAILED)
            } finally {
                _state.update { it.copy(downloading = null) }
            }
        }
    }

    companion object {
        private const val ADDING = "adding"
        private const val ADDRESS = "address"
        private const val VPS = "vps"
        private const val SHARING = "sharing"

        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as ParadgmaApp
                MainViewModel(
                    computers = Computers(app),
                    network = app.network,
                    vpnActive = app::isVpnActive,
                    updateFile = File(app.cacheDir, "updates/Paradgma.apk"), // a pasta de res/xml/files.xml
                    saved = createSavedStateHandle(),
                )
            }
        }
    }
}
