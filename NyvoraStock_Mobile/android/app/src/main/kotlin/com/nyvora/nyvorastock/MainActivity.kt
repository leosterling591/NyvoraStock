package com.nyvora.nyvorastock

import android.content.ActivityNotFoundException
import android.content.Intent
import android.os.Build
import androidx.core.content.FileProvider
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "nyvora/natif").setMethodCallHandler { appel, resultat ->
            when (appel.method) {
                "dossiers" -> resultat.success(
                    mapOf("donnees" to filesDir.absolutePath, "cache" to cacheDir.absolutePath)
                )
                "appareil" -> resultat.success("${Build.MANUFACTURER} ${Build.MODEL}".trim())
                "ouvrir", "partager" -> {
                    val chemin = appel.argument<String>("chemin")
                    val type = appel.argument<String>("type") ?: "application/pdf"
                    if (chemin == null) {
                        resultat.error("ARGUMENT", "chemin manquant", null)
                        return@setMethodCallHandler
                    }
                    try {
                        val uri = FileProvider.getUriForFile(this, "$packageName.fichiers", File(chemin))
                        val intention = if (appel.method == "ouvrir") {
                            Intent(Intent.ACTION_VIEW).setDataAndType(uri, type)
                        } else {
                            Intent.createChooser(
                                Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, uri)
                                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION),
                                appel.argument<String>("titre")
                            )
                        }
                        intention.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                        startActivity(intention)
                        resultat.success(true)
                    } catch (e: ActivityNotFoundException) {
                        resultat.success(false)
                    } catch (e: IllegalArgumentException) {
                        resultat.error("FICHIER", e.message, null)
                    }
                }
                else -> resultat.notImplemented()
            }
        }
    }
}
