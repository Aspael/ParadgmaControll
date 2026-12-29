package io.github.aspael.paradgma.device

import android.content.Context
import com.google.android.gms.common.moduleinstall.ModuleInstall
import com.google.android.gms.common.moduleinstall.ModuleInstallRequest
import com.google.mlkit.common.MlKitException
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning

/**
 * Lê o QR Code do painel. O leitor é do Google Play Services: o app não pede acesso à câmera.
 * Ele abre por cima do app, então a resposta não pode depender de esta tela continuar visível.
 */
fun Context.scanPanelCode(onRead: (String?) -> Unit, onFailure: (downloading: Boolean) -> Unit) {
    val options = GmsBarcodeScannerOptions.Builder()
        .setBarcodeFormats(Barcode.FORMAT_QR_CODE)
        .enableAutoZoom()
        .build()
    val scanner = GmsBarcodeScanning.getClient(this, options)
    scanner.startScan()
        .addOnSuccessListener { onRead(it.rawValue) }
        .addOnFailureListener { error ->
            val downloading = error is MlKitException && error.errorCode == MlKitException.UNAVAILABLE
            if (downloading) {
                ModuleInstall.getClient(this).installModules(ModuleInstallRequest.newBuilder().addApi(scanner).build())
            }
            onFailure(downloading)
        }
}
