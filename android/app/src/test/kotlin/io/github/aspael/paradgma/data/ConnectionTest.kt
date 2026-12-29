package io.github.aspael.paradgma.data

import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.security.cert.CertificateException
import javax.net.ssl.SSLHandshakeException
import javax.net.ssl.SSLPeerUnverifiedException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class ConnectionTest {
    private val pc = "https://meu-pc.tail1234.ts.net"

    @Test
    fun `endereco vira origem https`() {
        assertEquals(pc, Address.normalize("  Meu-PC.tail1234.ts.net/ "))
        assertEquals(pc, Address.normalize("$pc/pair/#ABCD1234"))
        assertEquals(pc, Address.normalize("$pc:443"))
        assertEquals("$pc:8443", Address.normalize("$pc:8443/x?y=1"))
        listOf(
            "", "meu-pc", "http://meu-pc.ts.net", "https://", "https://a b.net",
            "https://eu:senha@pc.ts.net", "javascript:alert(1)", "file:///x.y",
        ).forEach { assertNull(it, Address.normalize(it)) }
    }

    @Test
    fun `do link so sobra o codigo de pareamento`() {
        assertEquals(Link(pc, "/pair/#ABCD2345"), Link.parse("$pc/pair/#ABCD2345"))
        assertEquals(Link(pc), Link.parse("$pc/pair/#ABCD2345/outra"))
        assertEquals(Link(pc), Link.parse("$pc/api/x?y#ABCD2345"))
        assertNull(Link.parse("$pc/pair/#<script>"))
        assertNull(Link.parse("WIFI:S:casa;;"))
    }

    @Test
    fun `idioma escolhido vai no endereco sem perder o codigo`() {
        assertEquals("$pc/", Link(pc).url(null))
        assertEquals("$pc/?language=es", Link(pc).url(Language.SPANISH))
        assertEquals("$pc/pair/?language=en#ABCD2345", Link(pc, "/pair/#ABCD2345").url(Language.ENGLISH))
    }

    @Test
    fun `so o Paradgma e aceito`() {
        assertEquals(Health.OK, Health.fromResponse(200, """{"status":"ok","version":"0.4.1"}"""))
        assertEquals(Health.NOT_PARADGMA, Health.fromResponse(200, "<html>login</html>"))
        assertEquals(Health.NOT_PARADGMA, Health.fromResponse(200, """{"status":"ok"}"""))
        assertEquals(Health.NOT_PARADGMA, Health.fromResponse(302, ""))
        assertEquals(Health.NOT_PARADGMA, Health.fromResponse(400, ""))
        assertEquals(Health.SERVER_STOPPED, Health.fromResponse(502, ""))
    }

    @Test
    fun `erro de rede aponta a causa`() {
        val expired = SSLHandshakeException("x").apply { initCause(CertificateException("expired")) }
        assertEquals(Health.BAD_CERTIFICATE, Health.fromError(expired, vpnActive = false))
        // Certificado de outro endereço.
        assertEquals(Health.BAD_CERTIFICATE, Health.fromError(SSLPeerUnverifiedException("x"), vpnActive = true))
        listOf(UnknownHostException(), SocketTimeoutException(), ConnectException()).forEach {
            assertEquals(Health.VPN_OFF, Health.fromError(it, vpnActive = false))
            assertEquals(Health.UNREACHABLE, Health.fromError(it, vpnActive = true))
        }
    }
}
