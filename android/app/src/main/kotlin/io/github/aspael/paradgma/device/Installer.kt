package io.github.aspael.paradgma.device

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

/** O FileProvider do AndroidManifest.xml. */
val Context.filesAuthority: String get() = "$packageName.files"

/** O Android mostra a confirmação e, na primeira vez, pede para liberar este app como fonte. false = não abriu. */
fun Context.installApk(file: File): Boolean = try {
    startActivity(
        Intent(Intent.ACTION_VIEW)
            .setDataAndType(FileProvider.getUriForFile(this, filesAuthority, file), "application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION),
    )
    true
} catch (_: ActivityNotFoundException) {
    false
}
