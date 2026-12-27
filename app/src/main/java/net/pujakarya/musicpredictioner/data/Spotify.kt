package net.pujakarya.musicpredictioner.data

import android.net.Uri
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.FormBody
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.security.KeyStore
import java.security.MessageDigest
import java.security.SecureRandom
import java.text.Normalizer
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Encrypts the Spotify sign-in with a key that never leaves this phone's secure storage. */
private object Vault {
    private const val ALIAS = "juke_spotify"

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .build(),
        )
        return gen.generateKey()
    }

    fun lock(text: String): String {
        val c = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key()) }
        return Base64.encodeToString(c.iv + c.doFinal(text.toByteArray()), Base64.NO_WRAP)
    }

    fun open(text: String): String? = runCatching {
        val b = Base64.decode(text, Base64.NO_WRAP)
        val c = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, b, 0, 12)) }
        String(c.doFinal(b, 12, b.size - 12))
    }.getOrNull()
}

@Serializable
private data class Tokens(
    @SerialName("access_token") val access: String = "",
    @SerialName("refresh_token") val refresh: String = "",
    @SerialName("expires_in") val expiresIn: Long = 3600,
    val until: Long = 0,
)

@Serializable
data class SpArtist(val name: String = "")

@Serializable
data class SpTrack(val uri: String = "", val name: String = "", val artists: List<SpArtist> = emptyList()) {
    val by: String get() = artists.joinToString(", ") { it.name }
}

@Serializable
private data class SpPage(val items: List<SpTrack> = emptyList())

@Serializable
private data class SpSearch(val tracks: SpPage = SpPage())

@Serializable
private data class SpId(val id: String = "")

class SpotifyException(val code: Int, message: String) : IOException(message)

/** Decides whether a Spotify search result is really the song we mean. When in doubt the person chooses. */
object SongMatch {
    fun plain(s: String): String =
        Normalizer.normalize(s, Normalizer.Form.NFKD).replace(Regex("\\p{M}+"), "").lowercase()
            .replace(Regex("[\\(\\[](feat|ft|with)[^\\)\\]]*[\\)\\]]"), " ").replace(Regex("\\b(feat|ft)\\.? .*$"), " ")
            .replace(Regex("[^\\p{L}\\p{N}]+"), " ").trim()

    private val between = Regex("\\s*(,|;|&|/|\\+|\\bfeat\\.?|\\bft\\.?|\\bx\\b|\\band\\b|\\bdan\\b)\\s*", RegexOption.IGNORE_CASE)

    fun same(song: String, artist: String, t: SpTrack): Boolean {
        val wanted = (artist.split(between) + artist).map(::plain).filter { it.isNotBlank() }.toSet()
        return plain(song) == plain(t.name) && t.artists.any { plain(it.name) in wanted }
    }
}

sealed interface SaveResult {
    data object Saved : SaveResult
    data object Already : SaveResult
    data class Choose(val options: List<SpTrack>) : SaveResult
    data object NotFound : SaveResult
}

/**
 * Only ever used to put songs the person chose into their own playlist. Nothing read here goes into the scores.
 * Sign-in is PKCE on Spotify's own page: the app never sees the password and has no client secret.
 */
class Spotify(private val prefs: Prefs, private val http: OkHttpClient = Http) {
    val connected: Boolean get() = prefs.spotifyTokens.isNotBlank() && prefs.spotifyClientId.isNotBlank()

    fun loginUrl(): String {
        val rnd = SecureRandom()
        fun word(n: Int) = ByteArray(n).also(rnd::nextBytes).let { Base64.encodeToString(it, Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING) }
        val verifier = word(64)
        val state = word(16)
        prefs.spotifyPending = "$state $verifier"
        val challenge = Base64.encodeToString(MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray()), Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING)
        return "https://accounts.spotify.com/authorize".toHttpUrl().newBuilder()
            .addQueryParameter("client_id", prefs.spotifyClientId)
            .addQueryParameter("response_type", "code")
            .addQueryParameter("redirect_uri", REDIRECT)
            .addQueryParameter("code_challenge_method", "S256")
            .addQueryParameter("code_challenge", challenge)
            .addQueryParameter("state", state)
            .addQueryParameter("scope", "playlist-modify-private playlist-read-private")
            .build().toString()
    }

    /** Handles the return from Spotify's page. False when the person said no or the answer is not ours. */
    suspend fun finishLogin(uri: Uri): Boolean = withContext(Dispatchers.IO) {
        val pending = prefs.spotifyPending.split(" ")
        prefs.spotifyPending = ""
        val code = uri.getQueryParameter("code")
        if (pending.size != 2 || code == null || uri.getQueryParameter("state") != pending[0]) return@withContext false
        token(FormBody.Builder().add("grant_type", "authorization_code").add("code", code).add("redirect_uri", REDIRECT).add("code_verifier", pending[1]), null)
        true
    }

    fun disconnect() {
        prefs.spotifyTokens = ""
        prefs.spotifyPlaylist = ""
        prefs.spotifyAuto = false
        prefs.savedSongs = emptySet()
    }

    private fun token(form: FormBody.Builder, old: Tokens?): Tokens {
        val req = Request.Builder().url("https://accounts.spotify.com/api/token").post(form.add("client_id", prefs.spotifyClientId).build()).build()
        http.newCall(req).execute().use { r ->
            val body = r.body?.string().orEmpty()
            if (!r.isSuccessful) {
                if (r.code == 400 && old != null) disconnect()       // Spotify ended the sign-in; ask again
                throw SpotifyException(if (old != null) 401 else r.code, "Spotify sign-in HTTP ${r.code}")
            }
            val t = AppJson.decodeFromString(Tokens.serializer(), body)
            val full = t.copy(refresh = t.refresh.ifBlank { old?.refresh.orEmpty() }, until = System.currentTimeMillis() + (t.expiresIn - 60) * 1000)
            prefs.spotifyTokens = Vault.lock(AppJson.encodeToString(Tokens.serializer(), full))
            return full
        }
    }

    private fun access(): String {
        val t = Vault.open(prefs.spotifyTokens)?.let { AppJson.decodeFromString(Tokens.serializer(), it) }
        if (t == null) {
            disconnect()
            throw SpotifyException(401, "Not signed in")
        }
        if (t.until > System.currentTimeMillis()) return t.access
        return token(FormBody.Builder().add("grant_type", "refresh_token").add("refresh_token", t.refresh), t).access
    }

    private fun call(req: Request.Builder): String {
        http.newCall(req.header("Authorization", "Bearer ${access()}").build()).execute().use { r ->
            if (!r.isSuccessful) throw SpotifyException(r.code, "Spotify HTTP ${r.code}")
            return r.body?.string().orEmpty()
        }
    }

    private fun search(song: String, artist: String): List<SpTrack> {
        val url = "https://api.spotify.com/v1/search".toHttpUrl().newBuilder()
            .addQueryParameter("q", "$song $artist").addQueryParameter("type", "track").addQueryParameter("limit", "10").build()
        return AppJson.decodeFromString(SpSearch.serializer(), call(Request.Builder().url(url))).tracks.items.filter { it.uri.startsWith("spotify:track:") }
    }

    private fun playlist(): String {
        prefs.spotifyPlaylist.takeIf { it.isNotBlank() }?.let { return it }
        val body = buildJsonObject {
            put("name", "Music Predictioner")
            put("public", false)
            put("description", "Picks saved from the Music Predictioner app")
        }
        val made = call(Request.Builder().url("https://api.spotify.com/v1/me/playlists").post(body.toString().toRequestBody(JSON)))
        return AppJson.decodeFromString(SpId.serializer(), made).id.also { prefs.spotifyPlaylist = it }
    }

    private fun send(uris: List<String>) {
        val body = buildJsonObject { put("uris", buildJsonArray { uris.forEach { add(JsonPrimitive(it)) } }) }.toString()
        fun post(id: String) = call(Request.Builder().url("https://api.spotify.com/v1/playlists/$id/items").post(body.toRequestBody(JSON)))
        try {
            post(playlist())
        } catch (e: SpotifyException) {
            if (e.code != 404) throw e
            prefs.spotifyPlaylist = ""      // the person deleted the playlist in Spotify: start a new one
            post(playlist())
        }
    }

    suspend fun save(p: Pick): SaveResult = withContext(Dispatchers.IO) {
        val song = p.song ?: return@withContext SaveResult.NotFound
        if (id(p) in prefs.savedSongs) return@withContext SaveResult.Already
        val exact = p.links.spotify.takeIf { it.exact }?.url?.let { Regex("/track/([A-Za-z0-9]{22})$").find(it)?.groupValues?.get(1) }
        if (exact != null) {
            keep(p, "spotify:track:$exact")
            return@withContext SaveResult.Saved
        }
        val found = search(song, p.artist)
        val match = found.firstOrNull { SongMatch.same(song, p.artist, it) }
        when {
            match != null -> {
                keep(p, match.uri)
                SaveResult.Saved
            }
            found.isEmpty() -> SaveResult.NotFound
            else -> SaveResult.Choose(found.take(3))
        }
    }

    suspend fun saveChosen(p: Pick, t: SpTrack) = withContext(Dispatchers.IO) { keep(p, t.uri) }

    private fun keep(p: Pick, uri: String) {
        send(listOf(uri))
        prefs.savedSongs = prefs.savedSongs + id(p)
    }

    companion object {
        const val REDIRECT = "musicpredictioner-login://callback"
        private val JSON = "application/json".toMediaType()
        fun id(p: Pick): String = p.rec ?: (p.artist + "|" + p.song)
    }
}
