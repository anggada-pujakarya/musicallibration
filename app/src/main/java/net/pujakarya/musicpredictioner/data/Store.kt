package net.pujakarya.musicpredictioner.data

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import net.pujakarya.musicpredictioner.BuildConfig
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.time.OffsetDateTime
import java.util.concurrent.TimeUnit

val Http: OkHttpClient by lazy {
    OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .addNetworkInterceptor { chain ->
            chain.proceed(
                chain.request().newBuilder()
                    .header("User-Agent", "Musicallibration/${BuildConfig.VERSION_NAME} (+https://github.com/${BuildConfig.GITHUB_REPO})")
                    .build(),
            )
        }
        .build()
}

/** Tiny file cache so the app opens instantly and works offline with the last list. */
class DiskCache(context: Context) {
    private val dir = File(context.filesDir, "lists").apply { mkdirs() }

    fun read(key: String): String? = runCatching { File(dir, "$key.json").takeIf { it.exists() }?.readText() }.getOrNull()

    fun write(key: String, value: String) {
        runCatching {
            val tmp = File(dir, "$key.json.tmp")
            tmp.writeText(value)
            tmp.renameTo(File(dir, "$key.json"))
        }
    }

    fun delete(key: String) {
        runCatching { File(dir, "$key.json").delete() }
    }
}

class Prefs(context: Context) {
    private val sp = context.getSharedPreferences("juke_prefs", Context.MODE_PRIVATE)

    var langEn: Boolean
        get() = sp.getBoolean("langEn", false)
        set(v) = sp.edit().putBoolean("langEn", v).apply()

    /** Size of the text on the strips, 0.85 to 1.4. */
    var textScale: Float
        get() = sp.getFloat("textScale", 1f).coerceIn(0.85f, 1.4f)
        set(v) = sp.edit().putFloat("textScale", v).apply()

    var notify: Boolean
        get() = sp.getBoolean("notify", false)
        set(v) = sp.edit().putBoolean("notify", v).apply()

    var notifiedDate: String
        get() = sp.getString("notifiedDate", "") ?: ""
        set(v) = sp.edit().putString("notifiedDate", v).apply()

    var lastUpdateCheck: Long
        get() = sp.getLong("lastUpdateCheck", 0L)
        set(v) = sp.edit().putLong("lastUpdateCheck", v).apply()

    /** The person's own Google Sheet with finds. Only opened, never read by the app. */
    var findsSheet: String
        get() = sp.getString("findsSheet", "") ?: ""
        set(v) = sp.edit().putString("findsSheet", v.trim()).apply()

    var spotifyClientId: String
        get() = sp.getString("spotifyClientId", "") ?: ""
        set(v) = sp.edit().putString("spotifyClientId", v.trim()).apply()

    var spotifyAuto: Boolean
        get() = sp.getBoolean("spotifyAuto", false)
        set(v) = sp.edit().putBoolean("spotifyAuto", v).apply()

    var spotifyAutoDate: String
        get() = sp.getString("spotifyAutoDate", "") ?: ""
        set(v) = sp.edit().putString("spotifyAutoDate", v).apply()

    var spotifyPlaylist: String
        get() = sp.getString("spotifyPlaylist", "") ?: ""
        set(v) = sp.edit().putString("spotifyPlaylist", v).apply()

    /** Encrypted by [Vault]; see Spotify.kt. */
    var spotifyTokens: String
        get() = sp.getString("spotifyTokens", "") ?: ""
        set(v) = sp.edit().putString("spotifyTokens", v).apply()

    /** Kept while the person is on Spotify's page, so the answer can be matched to our question. */
    var spotifyPending: String
        get() = sp.getString("spotifyPending", "") ?: ""
        set(v) = sp.edit().putString("spotifyPending", v).apply()

    var savedSongs: Set<String>
        get() = sp.getStringSet("savedSongs", emptySet())?.toSet() ?: emptySet()
        set(v) = sp.edit().putStringSet("savedSongs", v).apply()
}

/** Reads the lists the GitHub job publishes. Always answers from the phone first. */
class Store(context: Context, private val http: OkHttpClient = Http) {
    private val cache = DiskCache(context)

    private fun get(path: String): String? {
        val req = Request.Builder().url("https://raw.githubusercontent.com/${BuildConfig.GITHUB_REPO}/data/$path").build()
        http.newCall(req).execute().use { r ->
            if (r.code == 404) return null
            if (!r.isSuccessful) throw IOException("GitHub HTTP ${r.code}")
            return r.body?.string()
        }
    }

    private fun day(raw: String?): Day? = raw?.let { runCatching { AppJson.decodeFromString(Day.serializer(), it) }.getOrNull() }?.takeIf { it.date.isNotBlank() }

    /** The list to show now. A list that arrived early waits in "next" until 09:00 WIB. */
    fun current(now: OffsetDateTime = OffsetDateTime.now()): Day? {
        val raw = cache.read("next")
        val next = day(raw)
        if (raw != null && next != null && next.visible(now)) {
            cache.write("today", raw)
            cache.delete("next")
        }
        return day(cache.read("today"))
    }

    /** The list that is waiting for 09:00, if any. */
    fun waiting(): Day? = day(cache.read("next"))

    fun results(): Results? = cache.read("results")?.let { runCatching { AppJson.decodeFromString(Results.serializer(), it) }.getOrNull() }

    /** Downloads the newest list. Returns false when the job has not published anything yet. */
    suspend fun refresh(now: OffsetDateTime = OffsetDateTime.now()): Boolean = withContext(Dispatchers.IO) {
        val raw = get("today.json") ?: return@withContext false
        val d = day(raw) ?: throw IOException("Unreadable list")
        // During the warm-up nothing is a prediction, so a first-time user does not have to wait for 09:00.
        if (d.visible(now) || (!d.ready && cache.read("today") == null)) {
            cache.write("today", raw)
            cache.delete("next")
        } else {
            cache.write("next", raw)
        }
        get("results.json")?.let { cache.write("results", it) }
        true
    }

    /** A locked list from the past. It can never change, so one download is enough. */
    suspend fun past(date: String): Day? = withContext(Dispatchers.IO) {
        if (!Regex("\\d{4}-\\d{2}-\\d{2}").matches(date)) return@withContext null
        day(cache.read("past-$date")) ?: get("picks/$date.json")?.let { raw -> day(raw)?.also { cache.write("past-$date", raw) } }
    }
}
