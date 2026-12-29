package net.pujakarya.musicpredictioner

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import net.pujakarya.musicpredictioner.daily.Daily
import net.pujakarya.musicpredictioner.daily.JukeWidget
import net.pujakarya.musicpredictioner.data.Day
import net.pujakarya.musicpredictioner.data.Lane
import net.pujakarya.musicpredictioner.data.Pick
import net.pujakarya.musicpredictioner.data.Prefs
import net.pujakarya.musicpredictioner.data.Results
import net.pujakarya.musicpredictioner.data.SaveResult
import net.pujakarya.musicpredictioner.data.SpTrack
import net.pujakarya.musicpredictioner.data.Spotify
import net.pujakarya.musicpredictioner.data.SpotifyException
import net.pujakarya.musicpredictioner.data.Store
import net.pujakarya.musicpredictioner.data.UpdateInfo
import net.pujakarya.musicpredictioner.data.Updater
import net.pujakarya.musicpredictioner.ui.Lang
import net.pujakarya.musicpredictioner.ui.StoryCard
import java.io.File
import java.io.IOException

enum class Tab { PICKS, TOP50, SCORE, SETTINGS }

data class UpdateUi(
    val checking: Boolean = false,
    val info: UpdateInfo? = null,
    val progress: Float? = null,
    val downloaded: File? = null,
)

data class Choice(val pick: Pick, val options: List<SpTrack>)

data class UiState(
    val lang: Lang = Lang.ID,
    val textScale: Float = 1f,
    val tab: Tab = Tab.PICKS,
    val lane: Lane = Lane.A,
    val genre: String? = null,
    val day: Day? = null,
    val waiting: Boolean = false,
    val results: Results? = null,
    val past: Day? = null,
    val pastLoading: Boolean = false,
    val selected: String? = null,
    /** On the folded screen a chosen strip opens over the list. */
    val open: Boolean = false,
    val loading: Boolean = false,
    val error: String? = null,
    val message: String? = null,
    val notify: Boolean = false,
    val findsSheet: String = "",
    val spotifyId: String = "",
    val spotifyOn: Boolean = false,
    val spotifyAuto: Boolean = false,
    val saved: Set<String> = emptySet(),
    val saving: Boolean = false,
    val choice: Choice? = null,
    val update: UpdateUi = UpdateUi(),
) {
    /** What the strips on screen come from: the top 50, a past day, or today. */
    val list: List<Pick>
        get() = when (tab) {
            Tab.TOP50 -> day?.chart.orEmpty()
            Tab.SCORE -> past?.lane(lane).orEmpty()
            else -> day?.lane(lane).orEmpty()
        }

    /** Genres found in the list, in a steady order. "" stands for artists nobody has tagged yet. */
    val genres: List<String> get() = list.map { it.genre.orEmpty() }.distinct().sortedWith(compareBy({ it.isEmpty() }, { it }))
    val shown: List<Pick> get() = if (genre == null || genre !in genres) list else list.filter { it.genre.orEmpty() == genre }
    val current: Pick? get() = shown.firstOrNull { it.key == selected } ?: shown.firstOrNull()
}

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = Prefs(app)
    private val store = Store(app)
    private val spotify = Spotify(prefs)
    private val updater = Updater(app)
    private var lastRefresh = 0L

    private val _state = MutableStateFlow(
        UiState(
            lang = if (prefs.langEn) Lang.EN else Lang.ID, textScale = prefs.textScale, notify = prefs.notify,
            findsSheet = prefs.findsSheet, spotifyId = prefs.spotifyClientId, spotifyOn = spotify.connected, spotifyAuto = prefs.spotifyAuto, saved = prefs.savedSongs,
        ),
    )
    val state = _state.asStateFlow()

    init {
        Daily.schedule(app)
    }

    private fun t(id: String, en: String): String = if (_state.value.lang == Lang.EN) en else id

    private fun errorText(e: Throwable): String = when {
        e is SpotifyException && e.code == 401 -> t("Sambungan Spotify berakhir. Sambungkan lagi di Setelan.", "The Spotify connection has ended. Connect again in Settings.")
        e is SpotifyException && e.code == 403 -> t(
            "Spotify menolak. Pastikan akun ini Premium dan terdaftar di aplikasi Spotify Developer-mu.",
            "Spotify refused. Check that this account has Premium and is listed in your Spotify developer app.",
        )
        e is SpotifyException && e.code == 429 -> t("Spotify sedang membatasi permintaan. Coba lagi nanti.", "Spotify is limiting requests. Try again later.")
        e is SpotifyException -> t("Spotify bermasalah (${e.code}). Coba lagi.", "Spotify had a problem (${e.code}). Try again.")
        e is IOException -> t("Tidak bisa terhubung. Yang tampil adalah daftar tersimpan.", "Can't connect. Showing the saved list.")
        else -> t("Ada masalah: ", "Something went wrong: ") + (e.message ?: e.javaClass.simpleName)
    }

    /* ---------------- Lists ---------------- */

    private fun showSaved() {
        val day = store.current()
        _state.update { it.copy(day = day, waiting = store.waiting() != null, results = store.results(), spotifyOn = spotify.connected) }
        JukeWidget.push(getApplication(), day)
    }

    fun onResume() {
        viewModelScope.launch {
            withContext(Dispatchers.IO) { showSaved() }
            if (System.currentTimeMillis() - lastRefresh > 10 * 60_000L) refresh(manual = false)
        }
        if (System.currentTimeMillis() - prefs.lastUpdateCheck > 12 * 3600_000L) checkUpdate(manual = false)
    }

    fun refresh(manual: Boolean) {
        if (_state.value.loading) return
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val any = store.refresh()
                lastRefresh = System.currentTimeMillis()
                withContext(Dispatchers.IO) { showSaved() }
                if (!any && manual) say(t("Daftar pertama belum terbit.", "The first list isn't out yet."))
                autoSave()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.update { it.copy(error = errorText(e)) }
            }
            _state.update { it.copy(loading = false) }
        }
    }

    fun openPast(date: String?) {
        if (date == null) {
            _state.update { it.copy(past = null, open = false, selected = null, genre = null) }
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(pastLoading = true) }
            try {
                val d = store.past(date)
                _state.update { it.copy(past = d, selected = null, genre = null, lane = Lane.A) }
                if (d == null) say(t("Daftar hari itu tidak ditemukan.", "That day's list wasn't found."))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                say(errorText(e))
            }
            _state.update { it.copy(pastLoading = false) }
        }
    }

    /* ---------------- Moving around ---------------- */

    fun tab(tab: Tab) = _state.update { it.copy(tab = tab, open = false, selected = null, genre = null, past = null) }
    fun lane(l: Lane) = _state.update { it.copy(lane = l, selected = null, genre = null) }
    fun genre(g: String?) = _state.update { it.copy(genre = g, selected = null) }
    fun pick(p: Pick) = _state.update { it.copy(selected = p.key, open = true) }
    fun close() = _state.update { it.copy(open = false) }
    fun say(m: String) = _state.update { it.copy(message = m) }
    fun said() = _state.update { it.copy(message = null) }

    fun lang(l: Lang) {
        prefs.langEn = l == Lang.EN
        _state.update { it.copy(lang = l, error = null) }
        JukeWidget.push(getApplication(), _state.value.day)
    }

    fun textScale(v: Float) {
        prefs.textScale = v
        _state.update { it.copy(textScale = v) }
    }

    fun notify(on: Boolean) {
        prefs.notify = on
        _state.update { it.copy(notify = on) }
        Daily.schedule(getApplication())
    }

    fun notifyRefused() {
        notify(false)
        say(t("Izin notifikasi ditolak. Aktifkan lewat setelan ponsel.", "Notifications are blocked. Turn them on in the phone's settings."))
    }

    /* ---------------- Own finds: typed in a Google Sheet, judged by the engine ---------------- */

    fun findsSheet(v: String) {
        val clean = v.trim()
        if (clean.isNotEmpty() && !clean.startsWith("https://docs.google.com/spreadsheets/")) {
            say(t("Itu bukan link Google Sheet.", "That isn't a Google Sheet link."))
            return
        }
        prefs.findsSheet = clean
        _state.update { it.copy(findsSheet = clean) }
        say(if (clean.isEmpty()) t("Link dihapus.", "Link removed.") else t("Link tersimpan.", "Link saved."))
    }

    /** The sheet to open, or null after sending the person to the place where its link goes. */
    fun findsSheetOrAsk(): String? = prefs.findsSheet.ifBlank {
        tab(Tab.SETTINGS)
        say(t("Tempel dulu link Google Sheet temuanmu di sini.", "First paste the link to your finds sheet here."))
        null
    }

    /* ---------------- Story card ---------------- */

    fun share(p: Pick, dateText: String) {
        val s = _state.value
        val source = if (s.tab == Tab.SCORE) s.past else s.day
        viewModelScope.launch {
            try {
                withContext(Dispatchers.Default) { StoryCard.share(getApplication(), p, s.lane, dateText, source?.ready == true, s.lang) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                say(errorText(e))
            }
        }
    }

    /* ---------------- Spotify: only ever adds songs the person chose ---------------- */

    fun spotifyId(v: String) {
        val clean = v.trim()
        if (clean != prefs.spotifyClientId) spotify.disconnect()
        prefs.spotifyClientId = clean
        _state.update { it.copy(spotifyId = clean, spotifyOn = spotify.connected, spotifyAuto = prefs.spotifyAuto, saved = prefs.savedSongs) }
    }

    fun spotifyLoginUrl(): String? {
        if (!Regex("[0-9a-f]{32}").matches(prefs.spotifyClientId)) {
            say(t("Client ID terdiri dari 32 huruf dan angka.", "A Client ID is 32 letters and numbers."))
            return null
        }
        return spotify.loginUrl()
    }

    fun spotifyReturn(uri: Uri) {
        viewModelScope.launch {
            try {
                val ok = spotify.finishLogin(uri)
                say(if (ok) t("Spotify tersambung.", "Spotify is connected.") else t("Spotify belum tersambung.", "Spotify was not connected."))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                say(errorText(e))
            }
            _state.update { it.copy(spotifyOn = spotify.connected, tab = Tab.SETTINGS) }
        }
    }

    fun spotifyOff() {
        spotify.disconnect()
        _state.update { it.copy(spotifyOn = false, spotifyAuto = false, saved = emptySet()) }
    }

    fun spotifyAuto(on: Boolean) {
        prefs.spotifyAuto = on
        if (on) prefs.spotifyAutoDate = _state.value.day?.date.orEmpty()       // starts with the next list
        _state.update { it.copy(spotifyAuto = on) }
    }

    private fun afterSpotify() = _state.update { it.copy(saved = prefs.savedSongs, saving = false, spotifyOn = spotify.connected, spotifyAuto = prefs.spotifyAuto) }

    fun save(p: Pick) {
        if (_state.value.saving) return
        if (!spotify.connected) {
            say(t("Sambungkan Spotify dulu di Setelan.", "Connect Spotify in Settings first."))
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(saving = true) }
            try {
                when (val r = spotify.save(p)) {
                    SaveResult.Saved -> say(t("Masuk ke playlist Musicallibration.", "Added to your Musicallibration playlist."))
                    SaveResult.Already -> say(t("Sudah ada di playlist.", "Already in the playlist."))
                    SaveResult.NotFound -> say(t("Lagu ini tidak ditemukan di Spotify.", "This song wasn't found on Spotify."))
                    is SaveResult.Choose -> _state.update { it.copy(choice = Choice(p, r.options)) }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                say(errorText(e))
            }
            afterSpotify()
        }
    }

    fun choose(t: SpTrack?) {
        val c = _state.value.choice ?: return
        _state.update { it.copy(choice = null) }
        if (t == null) return
        viewModelScope.launch {
            _state.update { it.copy(saving = true) }
            try {
                spotify.saveChosen(c.pick, t)
                say(this@AppViewModel.t("Masuk ke playlist Musicallibration.", "Added to your Musicallibration playlist."))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                say(errorText(e))
            }
            afterSpotify()
        }
    }

    /** Saves a whole list. Songs Spotify can't match for certain are counted, never guessed. */
    fun saveAll(list: List<Pick>) {
        if (_state.value.saving) return
        if (!spotify.connected) {
            say(t("Sambungkan Spotify dulu di Setelan.", "Connect Spotify in Settings first."))
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(saving = true) }
            var added = 0
            var unsure = 0
            try {
                list.filter { it.song != null }.forEach { p ->
                    when (spotify.save(p)) {
                        SaveResult.Saved -> added++
                        SaveResult.Already -> Unit
                        else -> unsure++
                    }
                }
                say(
                    t("$added lagu masuk ke playlist.", "$added songs added to the playlist.") +
                        if (unsure > 0) t(" $unsure belum pasti, tambahkan lewat tombol +.", " $unsure weren't certain; add them with the + button.") else "",
                )
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                say(errorText(e))
            }
            afterSpotify()
        }
    }

    private fun autoSave() {
        val d = _state.value.day ?: return
        if (!prefs.spotifyAuto || !spotify.connected || !d.ready || prefs.spotifyAutoDate == d.date) return
        prefs.spotifyAutoDate = d.date
        saveAll(d.hits)
    }

    /* ---------------- App self-update ---------------- */

    fun checkUpdate(manual: Boolean) {
        viewModelScope.launch {
            _state.update { it.copy(update = it.update.copy(checking = true)) }
            try {
                val info = updater.latest()?.takeIf { it.isNewer }
                prefs.lastUpdateCheck = System.currentTimeMillis()
                _state.update { it.copy(update = it.update.copy(info = info)) }
                if (manual && info == null) say(t("Aplikasi sudah versi terbaru.", "The app is up to date."))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (manual) say(errorText(e))
            }
            _state.update { it.copy(update = it.update.copy(checking = false)) }
        }
    }

    fun downloadUpdate() {
        val u = _state.value.update
        val info = u.info ?: return
        if (u.downloaded != null) return installUpdate()
        if (u.progress != null) return
        viewModelScope.launch {
            _state.update { it.copy(update = it.update.copy(progress = 0f)) }
            try {
                val file = updater.download(info) { p -> _state.update { s -> s.copy(update = s.update.copy(progress = p)) } }
                _state.update { it.copy(update = it.update.copy(progress = null, downloaded = file)) }
                installUpdate()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.update { it.copy(update = it.update.copy(progress = null)) }
                say(errorText(e))
            }
        }
    }

    private fun installUpdate() {
        val file = _state.value.update.downloaded ?: return
        if (!updater.canInstall()) {
            say(t("Izinkan \"Instal aplikasi tidak dikenal\" untuk Musicallibration, lalu ketuk Instal lagi.", "Allow \"Install unknown apps\" for Musicallibration, then tap Install again."))
            updater.openInstallPermissionSettings()
            return
        }
        updater.install(file)
    }
}
