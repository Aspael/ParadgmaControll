package io.github.aspael.paradgma

import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import io.github.aspael.paradgma.data.Language
import io.github.aspael.paradgma.data.Link
import io.github.aspael.paradgma.device.PageOpener
import io.github.aspael.paradgma.device.installApk
import io.github.aspael.paradgma.device.scanPanelCode
import io.github.aspael.paradgma.device.sharedData
import io.github.aspael.paradgma.ui.MainScreen
import io.github.aspael.paradgma.ui.MainViewModel
import io.github.aspael.paradgma.ui.MainViewModel.Event
import io.github.aspael.paradgma.ui.Message
import io.github.aspael.paradgma.ui.ParadgmaTheme
import java.util.Locale
import kotlinx.coroutines.launch

/**
 * A única tela do app: os computadores salvos e o campo para adicionar outro.
 * O endereço é testado antes de salvar e a cada conexão. Depois disso, quem aparece é o
 * Paradgma do próprio PC, num TWA: aparelho não pareado cai na tela de pareamento dele.
 */
class MainActivity : ComponentActivity() {
    private val model: MainViewModel by viewModels { MainViewModel.Factory }
    private val opener = PageOpener(this)
    private var covered = false // a imagem de abertura tomou o lugar da tela

    override fun attachBaseContext(base: Context) {
        super.attachBaseContext(base)
        val language = Language.chosen(base) ?: return
        applyOverrideConfiguration(
            Configuration().apply {
                fontScale = 0f // 0 = mantém o tamanho de letra do celular
                setLocale(Locale.forLanguageTag(language.code))
            },
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        showScreen()
        val link = intent.takeIf { it.action == Intent.ACTION_VIEW }?.dataString?.let(Link::parse)
        model.start(intent.sharedData(), link)
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) { model.events.collect(::handle) }
        }
    }

    override fun onRestart() {
        super.onRestart()
        if (covered) showScreen() // voltou do Chrome
    }

    override fun onDestroy() {
        opener.close()
        super.onDestroy()
    }

    private fun showScreen() {
        covered = false
        setContent { ParadgmaTheme { MainScreen(model, onScan = ::scan, onLanguage = ::choose) } }
    }

    private fun choose(language: Language) {
        language.save(this)
        recreate() // os textos vêm dos recursos do idioma, e o MainViewModel guarda o resto
    }

    private fun handle(event: Event) = when (event) {
        is Event.Open -> {
            covered = true
            opener.open(event.link, event.shared)
        }
        is Event.Install -> if (!installApk(event.file)) model.show(Message.UPDATE_FAILED) else Unit
    }

    private fun scan() {
        model.show(null)
        scanPanelCode(
            onRead = model::scanned,
            onFailure = { downloading -> model.show(if (downloading) Message.SCANNER_DOWNLOADING else Message.SCAN_FAILED) },
        )
    }
}
