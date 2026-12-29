package io.github.aspael.paradgma.ui

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isDialog
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.lifecycle.ViewModelProvider
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import io.github.aspael.paradgma.MainActivity
import io.github.aspael.paradgma.ParadgmaApp
import io.github.aspael.paradgma.R
import io.github.aspael.paradgma.data.Computers
import io.github.aspael.paradgma.data.Health
import io.github.aspael.paradgma.data.Language
import io.github.aspael.paradgma.data.Network
import io.github.aspael.paradgma.data.Release
import java.io.File
import java.io.IOException
import kotlinx.coroutines.awaitCancellation
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

class FakeNetwork : Network {
    var health: Health? = null // null = o teste nunca termina
    var update: Release? = null
    val checked = mutableListOf<String>()

    override suspend fun checkHealth(origin: String, vpnActive: Boolean): Health {
        checked += origin
        return health ?: awaitCancellation()
    }

    override suspend fun findUpdate() = update

    override suspend fun download(release: Release, target: File, onProgress: (percent: Int) -> Unit) = throw IOException("x")
}

class TestApp : ParadgmaApp() {
    override val network = FakeNetwork()
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], application = TestApp::class, qualifiers = "pt-w411dp-h891dp")
class MainScreenTest {
    @get:Rule
    val compose = createEmptyComposeRule()

    private val pc = "https://meu-pc.tail1234.ts.net"
    private val label = "meu-pc.tail1234.ts.net"
    private val app: TestApp = ApplicationProvider.getApplicationContext()
    private val computers = Computers(app)
    private lateinit var scenario: ActivityScenario<MainActivity>

    private fun open(intent: Intent = Intent()) {
        scenario = ActivityScenario.launch(intent.setClass(app as Context, MainActivity::class.java))
    }

    private fun model(use: MainViewModel.() -> Unit) = scenario.onActivity { ViewModelProvider(it)[MainViewModel::class.java].use() }

    private fun text(id: Int, vararg args: Any) = compose.onNodeWithText(app.getString(id, *args))

    private fun field() = compose.onNodeWithContentDescription(app.getString(R.string.address))

    private fun missing(id: Int) = compose.onAllNodesWithText(app.getString(id)).assertCountEquals(0)

    @After
    fun close() = scenario.close()

    @Test
    fun `primeira vez mostra so o campo`() {
        open()
        field().assertIsDisplayed()
        missing(R.string.add)
        missing(R.string.cancel)
        field().performTextInput("http://meu-pc")
        text(R.string.connect).performClick()
        text(R.string.invalid_title).assertIsDisplayed()
        assertTrue(app.network.checked.isEmpty())
    }

    @Test
    fun `teste que falha explica e nao salva`() {
        open()
        field().performTextInput(label)
        Health.entries.filter { it != Health.OK }.forEach {
            app.network.health = it
            text(R.string.connect).performClick()
            text(Message.of(it)!!.title).performScrollTo().assertIsDisplayed()
        }
        assertTrue(computers.all().isEmpty())
    }

    @Test
    fun `teste que passa salva uma vez e da para remover`() {
        app.network.health = Health.OK
        open()
        repeat(2) { model { scanned("$pc/pair/#ABCD2345") } }
        compose.waitForIdle()
        assertEquals(listOf(pc), computers.all())
        missing(R.string.address)
        text(R.string.add).assertIsDisplayed()

        text(R.string.remove).performClick()
        compose.onNode(hasText(app.getString(R.string.remove)) and hasAnyAncestor(isDialog())).performClick()
        compose.waitForIdle()
        assertTrue(computers.all().isEmpty())
        field().assertIsDisplayed()
    }

    @Test
    fun `QR Code do painel conecta e outro e recusado`() {
        open()
        model { scanned("https://exemplo.com:99999/") }
        text(R.string.scan_other_title).assertIsDisplayed()
        model { scanned("$pc/pair/#ABCD2345") }
        field().assertTextContains(label)
        text(R.string.testing).performScrollTo().assertIsDisplayed()
        assertEquals(listOf(pc), app.network.checked)
    }

    @Test
    fun `link de outro app espera o toque`() {
        open(Intent(Intent.ACTION_VIEW, Uri.parse("$pc/pair/#ABCD2345")))
        field().assertTextContains(label)
        missing(R.string.testing)
        assertTrue(app.network.checked.isEmpty())
        assertTrue(computers.all().isEmpty())
    }

    @Test
    fun `compartilhar vai direto para o unico computador`() {
        val share = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, "comprar tinta")
        open(share)
        text(R.string.share_first).assertIsDisplayed()
        scenario.close()
        computers.add(pc)
        open(share)
        text(R.string.testing).assertIsDisplayed()
        assertEquals(listOf(pc), app.network.checked)
    }

    @Test
    fun `entrar pela VPS pede o dominio e salva igual`() {
        open()
        text(R.string.vps_enter).performScrollTo().performClick()
        val vps = compose.onNodeWithContentDescription(app.getString(R.string.vps_address))
        text(R.string.vps_help).assertIsDisplayed()
        text(R.string.connect).performClick()
        text(R.string.vps_invalid).performScrollTo().assertIsDisplayed()

        app.network.health = Health.OK
        vps.performTextInput("paradgma.exemplo.com")
        text(R.string.connect).performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(listOf("https://paradgma.exemplo.com"), computers.all())
    }

    @Test
    fun `bandeira troca o idioma na hora e fica salva`() {
        open()
        field().performTextInput("meu-pc")
        compose.onNodeWithText("English").performScrollTo().performClick()
        compose.waitForIdle()
        compose.onNodeWithText("Connect").assertExists()
        compose.onNodeWithText("English").assertIsSelected()
        compose.onNodeWithContentDescription("Computer address").assertTextContains("meu-pc")
        scenario.close()
        open()
        compose.onNodeWithText("Connect").assertExists()
        compose.onNodeWithText("Español").performScrollTo().performClick()
        compose.waitForIdle()
        compose.onNodeWithText("Leer el código QR del panel").assertExists()
        assertEquals(Language.SPANISH, Language.chosen(app))
    }

    @Test
    fun `girar o celular mantem o que foi digitado`() {
        open()
        field().performTextInput("meu-pc.tail")
        scenario.recreate()
        field().assertTextContains("meu-pc.tail")
    }

    @Test
    fun `atualizacao mostra a versao e avisa se falhar`() {
        app.network.update = Release("9.0.0", "", "")
        open()
        text(R.string.update_title, "9.0.0").assertIsDisplayed()
        text(R.string.update_button).performClick()
        text(R.string.update_failed_title).performScrollTo().assertIsDisplayed()
        text(R.string.update_button).assertIsDisplayed()
    }
}
