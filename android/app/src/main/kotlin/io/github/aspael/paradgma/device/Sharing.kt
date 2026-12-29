package io.github.aspael.paradgma.device

import android.content.Intent
import androidx.browser.trusted.sharing.ShareData
import androidx.browser.trusted.sharing.ShareTarget
import com.google.androidbrowserhelper.trusted.SharingUtils

/** O que outro app mandou em Compartilhar › Paradgma, ou null. */
fun Intent.sharedData(): ShareData? {
    if (!SharingUtils.isShareIntent(this)) return null
    val found = SharingUtils.retrieveShareDataFromIntent(this) ?: return null
    val files = found.uris.orEmpty().filter { it?.scheme == "content" }
    if (files.isEmpty() && found.text == null && found.title == null) return null
    return ShareData(found.title, found.text, files)
}

/** O mesmo share_target de app/public/manifest.webmanifest. */
fun shareTarget(origin: String) = ShareTarget(
    "$origin/share/",
    ShareTarget.METHOD_POST,
    ShareTarget.ENCODING_TYPE_MULTIPART,
    ShareTarget.Params("title", "text", listOf(ShareTarget.FileFormField("files", listOf("*/*")))),
)
