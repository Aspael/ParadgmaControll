package io.github.aspael.paradgma.data

import java.io.ByteArrayOutputStream
import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class ReleaseTest {
    private val sum = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" // "abc"
    private val url = "https://github.com/Aspael/ParadgmaControll/releases/download/v0.5.0/Paradgma-0.5.0.apk"

    private fun json(
        tag: String = "v0.5.0",
        name: String = "Paradgma-0.5.0.apk",
        url: String = this.url,
        digest: String = "\"sha256:$sum\"",
    ) = """{"tag_name":"$tag","assets":[{"name":"x.zip"},{"name":"$name","browser_download_url":"$url","digest":$digest}]}"""

    @Test
    fun `so oferece um APK mais novo e com soma`() {
        assertEquals(Release("0.5.0", url, sum), Release.parse(json(), installed = 401))
        assertNull(Release.parse(json(), installed = 500))
        assertNull(Release.parse(json(name = "Paradgma-0.5.0-setup.exe"), installed = 401))
        assertNull(Release.parse(json(url = "https://evil.example/x.apk"), installed = 401))
        assertNull(Release.parse(json(digest = "null"), installed = 401))
        assertNull(Release.parse(json(tag = "nightly"), installed = 401))
    }

    @Test
    fun `a copia confere tamanho e soma`() {
        val seen = mutableListOf<Int>()
        assertEquals(sum, Release.copy("abc".byteInputStream(), ByteArrayOutputStream(), limit = 3) { seen += it })
        assertEquals(listOf(3), seen)
        assertThrows(IOException::class.java) { Release.copy("abcd".byteInputStream(), ByteArrayOutputStream(), limit = 3) }
    }
}
