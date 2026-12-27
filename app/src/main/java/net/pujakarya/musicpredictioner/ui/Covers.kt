package net.pujakarya.musicpredictioner.ui

import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import net.pujakarya.musicpredictioner.data.Http
import okhttp3.Request

/** Album covers are loaded only while they are on screen and kept in memory only. They belong to their owners. */
private object CoverCache {
    val found = LruCache<String, ImageBitmap>(40)
    val missing: MutableSet<String> = java.util.Collections.synchronizedSet(mutableSetOf<String>())
}

@Composable
fun rememberCover(url: String?): ImageBitmap? {
    val image by produceState(initialValue = url?.let { CoverCache.found.get(it) }, url) {
        value = url?.let { CoverCache.found.get(it) }
        if (url == null || value != null || url in CoverCache.missing) return@produceState
        value = withContext(Dispatchers.IO) {
            try {
                Http.newCall(Request.Builder().url(url).build()).execute().use { r ->
                    if (r.code == 404) CoverCache.missing += url
                    val bytes = if (r.isSuccessful) r.body?.bytes() else null
                    bytes?.let { BitmapFactory.decodeByteArray(it, 0, it.size) }?.asImageBitmap()?.also { CoverCache.found.put(url, it) }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                null
            }
        }
    }
    return image
}
