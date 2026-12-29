package io.github.aspael.paradgma.device

import android.app.Activity
import android.widget.ImageView
import androidx.browser.customtabs.CustomTabColorSchemeParams
import androidx.browser.trusted.TrustedWebActivityIntentBuilder
import androidx.browser.trusted.sharing.ShareData
import androidx.core.net.toUri
import com.google.androidbrowserhelper.trusted.TwaLauncher
import com.google.androidbrowserhelper.trusted.splashscreens.PwaWrapperSplashScreenStrategy
import io.github.aspael.paradgma.R
import io.github.aspael.paradgma.data.Language
import io.github.aspael.paradgma.data.Link

/** Abre o Paradgma do PC num TWA, com a imagem de abertura no lugar da tela do app. */
class PageOpener(private val activity: Activity) {
    private var launcher: TwaLauncher? = null
    private var splash: PwaWrapperSplashScreenStrategy? = null

    /** Sem o assetlinks.json (Paradgma antigo) ou sem o Chrome, abre igual, só que com a barra de endereço. */
    fun open(link: Link, shared: ShareData?) {
        close()
        val surface = activity.getColor(R.color.surface)
        val colors = CustomTabColorSchemeParams.Builder()
            .setToolbarColor(surface)
            .setNavigationBarColor(surface)
            .build()
        val page = TrustedWebActivityIntentBuilder(link.url(Language.chosen(activity)).toUri()).setDefaultColorSchemeParams(colors)
        if (shared != null) page.setShareParams(shareTarget(link.origin), shared)

        val opening = PwaWrapperSplashScreenStrategy(
            activity,
            R.drawable.splash,
            activity.getColor(R.color.background),
            ImageView.ScaleType.CENTER,
            null,
            FADE_OUT_MS,
            activity.filesAuthority,
        )
        opening.onActivityEnterAnimationComplete() // a tela já está aberta: não há animação para esperar
        splash = opening
        launcher = TwaLauncher(activity).apply { launch(page, null, opening, null) }
    }

    fun close() {
        launcher?.destroy()
        splash?.destroy()
        launcher = null
        splash = null
    }

    private companion object {
        const val FADE_OUT_MS = 200
    }
}
