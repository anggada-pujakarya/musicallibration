package net.pujakarya.musicpredictioner.ui

import android.Manifest
import android.annotation.SuppressLint
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Build
import android.webkit.WebView
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import net.pujakarya.musicpredictioner.AppViewModel
import net.pujakarya.musicpredictioner.BuildConfig
import net.pujakarya.musicpredictioner.Tab
import net.pujakarya.musicpredictioner.UiState
import net.pujakarya.musicpredictioner.data.Lane
import net.pujakarya.musicpredictioner.data.Pick
import net.pujakarya.musicpredictioner.data.Spotify
import net.pujakarya.musicpredictioner.data.Tally
import net.pujakarya.musicpredictioner.data.Verdict

@Composable
fun AppRoot(vm: AppViewModel, s: UiState, unfolded: Boolean) {
    val snack = remember { SnackbarHostState() }
    LaunchedEffect(s.message) {
        s.message?.let {
            snack.showSnackbar(it)
            vm.said()
        }
    }
    BackHandler(enabled = s.open && !unfolded) { vm.close() }
    BackHandler(enabled = s.tab == Tab.SCORE && s.past != null && (unfolded || !s.open)) { vm.openPast(null) }
    Box(Modifier.fillMaxSize().woodGrain().windowInsetsPadding(WindowInsets.safeDrawing)) {
        if (unfolded) {
            FoldPanes(
                Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                left = { LeftPane(vm, s, big = true) },
                right = {
                    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        TopKeys(vm, s)
                        when (s.tab) {
                            Tab.SETTINGS -> AboutPane(Modifier.weight(1f))
                            Tab.SCORE -> if (s.past == null) HowPane(Modifier.weight(1f)) else DetailPane(vm, s, Modifier.weight(1f))
                            else -> DetailPane(vm, s, Modifier.weight(1f))
                        }
                    }
                },
            )
        } else {
            Column(Modifier.fillMaxSize()) {
                Box(Modifier.weight(1f).padding(horizontal = 10.dp, vertical = 8.dp)) {
                    if (s.open && s.tab != Tab.SETTINGS && s.current != null) {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            TextButton(vm::close) { KeyText(tr("‹ Kembali ke daftar", "‹ Back to the list"), Juke.Glow) }
                            DetailPane(vm, s, Modifier.weight(1f))
                        }
                    } else {
                        LeftPane(vm, s, big = false)
                    }
                }
                BottomKeys(vm, s)
            }
        }
        SnackbarHost(snack, Modifier.align(Alignment.BottomCenter).padding(bottom = if (unfolded) 8.dp else 70.dp)) {
            Snackbar(it, containerColor = Juke.Cream, contentColor = Juke.Walnut)
        }
        s.choice?.let { c ->
            AlertDialog(
                onDismissRequest = { vm.choose(null) },
                confirmButton = { TextButton({ vm.choose(null) }) { KeyText(tr("Batal", "Cancel"), Juke.Glow) } },
                title = { Body(tr("Lagu yang mana?", "Which song?"), size = 20.sp, bold = true) },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Body(tr("Tidak ada yang persis sama dengan ${c.pick.song}, ${c.pick.artist}.", "Nothing exactly matches ${c.pick.song}, ${c.pick.artist}."), color = Juke.Soft)
                        c.options.forEach { o ->
                            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(5.dp)).background(Juke.Cream).clickable(role = Role.Button) { vm.choose(o) }.padding(12.dp)) {
                                Body(o.name, color = Juke.Walnut, bold = true)
                                Body(o.by, color = Juke.Cherry, size = 14.sp)
                            }
                        }
                    }
                },
                containerColor = Juke.Night,
            )
        }
    }
}

@Composable
private fun tabName(t: Tab): String = when (t) {
    Tab.PICKS -> tr("Pilihan", "Picks")
    Tab.TOP50 -> "Top 50"
    Tab.SCORE -> tr("Skor", "Score")
    Tab.SETTINGS -> tr("Setelan", "Settings")
}

@Composable
private fun TopKeys(vm: AppViewModel, s: UiState) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Tab.entries.forEach { t ->
            val on = t == s.tab
            Box(
                Modifier.clip(CircleShape).background(if (on) Juke.Amber else androidx.compose.ui.graphics.Color.Transparent)
                    .selectable(on, role = Role.Tab) { vm.tab(t) }.heightIn(min = 44.dp).padding(horizontal = 11.dp),
                contentAlignment = Alignment.Center,
            ) { KeyText(tabName(t), if (on) Juke.Walnut else Juke.Cream) }
        }
        // The slider needs room to be dragged. Where there is none it is still in Settings.
        BoxWithConstraints(Modifier.weight(1f), contentAlignment = Alignment.Center) {
            if (maxWidth >= 120.dp) TextSizeSlider(s.textScale, vm::textScale, Modifier.fillMaxWidth().padding(start = 8.dp))
        }
        LangButton(s.lang, vm::lang)
    }
}

@Composable
private fun BottomKeys(vm: AppViewModel, s: UiState) {
    Box(Modifier.fillMaxWidth().background(Juke.CherryTube).padding(top = 3.dp)) {
        Row(Modifier.fillMaxWidth().background(Juke.Night)) {
            Tab.entries.forEach { t ->
                val on = t == s.tab
                Box(Modifier.weight(1f).selectable(on, role = Role.Tab) { vm.tab(t) }.heightIn(min = 56.dp), contentAlignment = Alignment.Center) {
                    KeyText(tabName(t), if (on) Juke.Glow else Juke.Cream)
                }
            }
        }
    }
}

/* ---------------- Left: the rack ---------------- */

@Composable
private fun LeftPane(vm: AppViewModel, s: UiState, big: Boolean) {
    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Arch(Modifier.fillMaxWidth().weight(1f), big) {
            val sub = when (s.tab) {
                Tab.PICKS -> Fmt.date(s.day?.date, s.lang) ?: tr("Pilihan baru tiap hari pukul 09.00 WIB", "New picks every day at 09.00 WIB")
                Tab.TOP50 -> tr("Pendengar musik Indonesia, 7 hari", "Listeners of Indonesian music, 7 days")
                Tab.SCORE -> s.past?.let { Fmt.date(it.date, s.lang) } ?: tr("Mesin waktu", "Time machine")
                Tab.SETTINGS -> tr("Setelan", "Settings")
            }
            Marquee(sub, big) { if (!big) LangButton(s.lang, vm::lang) }
            when (s.tab) {
                Tab.SETTINGS -> SettingsList(vm, s, big)
                Tab.SCORE -> if (s.past == null) ScoreList(vm, s) else Rack(vm, s)
                else -> Rack(vm, s)
            }
        }
        if (s.tab == Tab.PICKS || (s.tab == Tab.SCORE && s.past != null)) LaneKeys(s.lane, if (s.tab == Tab.SCORE) Lane.entries - Lane.D else Lane.entries, vm::lane)
    }
}

@Composable
private fun ColumnScope.Rack(vm: AppViewModel, s: UiState) {
    val context = LocalContext.current
    val color = if (s.tab == Tab.TOP50) Juke.Cherry else Juke.lane(s.lane)
    val verdicts: Map<String, Verdict> = if (s.tab == Tab.SCORE) s.results?.days?.firstOrNull { it.date == s.past?.date }?.results.orEmpty() else emptyMap()
    val scroll = rememberLazyListState()
    LaunchedEffect(s.lane, s.tab, s.genre) { scroll.scrollToItem(0) }
    if (s.genres.size > 1) GenreRow(vm, s)
    LazyColumn(Modifier.weight(1f).fillMaxWidth(), scroll, contentPadding = androidx.compose.foundation.layout.PaddingValues(start = 9.dp, end = 9.dp, top = 3.dp, bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(7.dp)) {
        item(key = "note") { ListNote(vm, s) }
        items(s.shown, key = { it.key }) { p ->
            TitleStrip(
                p, color, lit = p.key == s.current?.key, verdict = verdicts[p.code] ?: p.verdict,
                onOpen = { vm.pick(p) }, onSpotify = { openUrl(context, p.links.spotify.url) }, onYt = { openUrl(context, p.links.ytmusic.url) },
            )
        }
    }
}

@Composable
private fun GenreRow(vm: AppViewModel, s: UiState) {
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 9.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        (listOf<String?>(null) + s.genres).forEach { g ->
            val on = g == s.genre
            Box(Modifier.heightIn(min = 48.dp).selectable(on, role = Role.RadioButton) { vm.genre(g) }, contentAlignment = Alignment.Center) {
                Text(
                    if (g == null) tr("Semua", "All") else genreName(g, s.lang),
                    Modifier.background(if (on) Juke.Amber else Juke.Walnut, CircleShape).border(1.5.dp, Juke.Amber, CircleShape).padding(horizontal = 13.dp, vertical = 6.dp),
                    color = if (on) Juke.Walnut else Juke.Cream, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = 13.sp,
                )
            }
        }
    }
}

/** One plain line about the state of the list: warm-up, empty, offline or loading. */
@Composable
private fun ListNote(vm: AppViewModel, s: UiState) {
    val d = if (s.tab == Tab.SCORE) s.past else s.day
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        s.error?.let { Body(it, Modifier.padding(horizontal = 6.dp), Juke.Soft, 14.sp) }
        if (d == null) {
            Body(tr("Daftar pertama sedang disiapkan. Datanya masih dikumpulkan.", "The first list is being prepared. Its data is still being collected."), Modifier.padding(6.dp), Juke.Cream)
            if (s.loading) CircularProgressIndicator(Modifier.size(28.dp).padding(2.dp), color = Juke.Amber)
            else Key({ vm.refresh(manual = true) }, Modifier.fillMaxWidth(), color = Juke.Amber) { KeyText(tr("Coba lagi", "Try again")) }
        } else {
            if (s.tab == Tab.PICKS && s.lane == Lane.D) {
                val context = LocalContext.current
                Body(
                    tr("Lagu dan artis yang kamu tambahkan sendiri. Tidak memengaruhi daftar A, B dan C.", "Songs and artists you added yourself. They never change lists A, B and C."),
                    Modifier.padding(horizontal = 6.dp), Juke.Glow, 14.sp,
                )
                Key({ vm.findsSheetOrAsk()?.let { openUrl(context, it) } }, Modifier.fillMaxWidth(), color = Juke.Amber) { KeyText(tr("+ Tambah temuan", "+ Add a find")) }
            } else if (!d.ready && s.tab == Tab.PICKS) {
                Body(
                    tr(
                        "Mengumpulkan data: ${d.daysSaved} dari ${d.daysNeeded} hari. Urutan ini pemanasan, belum prediksi.",
                        "Collecting data: ${d.daysSaved} of ${d.daysNeeded} days. This order is a warm-up, not a prediction yet.",
                    ),
                    Modifier.padding(horizontal = 6.dp), Juke.Glow, 14.sp,
                )
            }
            if (s.waiting && s.tab == Tab.PICKS) Body(tr("Daftar baru dibuka pukul 09.00 WIB.", "The new list opens at 09.00 WIB."), Modifier.padding(horizontal = 6.dp), Juke.Glow, 14.sp)
            if (s.shown.isEmpty()) {
                Body(
                    if (s.tab == Tab.PICKS && s.lane == Lane.D) tr("Belum ada temuan. Yang baru muncul di sini setelah dicek.", "No finds yet. New ones show up here once they are checked.")
                    else if (s.tab == Tab.PICKS && s.lane == Lane.A) tr("Belum ada lagu yang naik cukup jelas untuk dipilih.", "No song is climbing clearly enough to pick yet.")
                    else tr("Belum ada yang memenuhi syarat di daftar ini.", "Nothing qualifies for this list yet."),
                    Modifier.padding(6.dp),
                )
            }
        }
    }
}

/* ---------------- Right: the chosen song ---------------- */

@Composable
private fun DetailPane(vm: AppViewModel, s: UiState, modifier: Modifier) {
    val p = s.current
    val context = LocalContext.current
    val color = if (s.tab == Tab.TOP50) Juke.Cherry else Juke.lane(s.lane)
    if (p == null) {
        Box(modifier.fillMaxWidth(), contentAlignment = Alignment.Center) { Body(tr("Pilih satu strip di daftar.", "Choose a strip from the list."), color = Juke.Soft) }
        return
    }
    val source = if (s.tab == Tab.SCORE) s.past else s.day
    Column(modifier.fillMaxWidth().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(13.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Sleeve(p, color, 132.dp)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Text(p.song ?: p.artist, color = Juke.Cream, fontFamily = FontTyped, fontWeight = FontWeight.Bold, fontSize = 21.sp, lineHeight = 24.sp)
                if (p.song != null) Body(p.artist, color = Juke.Glow, size = 16.sp, bold = true)
                Fmt.date(p.firstRelease, s.lang)?.let { Body(tr("Rilis $it", "Released $it"), color = Juke.Soft, size = 14.sp) }
                p.genre?.let { Body(genreName(it, s.lang), color = Juke.Soft, size = 14.sp) }
            }
        }
        if (p.line.size > 1) {
            Box(Modifier.fillMaxWidth().background(Juke.Black, RoundedCornerShape(10.dp)).border(2.dp, Juke.PaperSoft, RoundedCornerShape(10.dp)).padding(14.dp)) {
                ClimbLine(p.line, source?.lineFrom)
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            Key({ openUrl(context, p.links.spotify.url) }, Modifier.weight(1f), color = Juke.Amber, edge = Juke.Amber.copy(red = .66f, green = .42f, blue = 0f)) { KeyText(tr("Buka di Spotify", "Open in Spotify")) }
            Key({ openUrl(context, p.links.ytmusic.url) }, Modifier.weight(1f)) { KeyText("YouTube Music") }
        }
        if (s.tab != Tab.TOP50 || p.song != null) {
            Row(horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                val saved = Spotify.id(p) in s.saved
                Key({ vm.save(p) }, Modifier.weight(1f), enabled = p.song != null && !s.saving && !saved) {
                    KeyText(if (saved) tr("✓ Di playlist", "✓ In playlist") else tr("+ Playlist Spotify", "+ Spotify playlist"))
                }
                if (s.tab != Tab.TOP50) {
                    val date = Fmt.date(source?.date, s.lang).orEmpty()
                    Key({ vm.share(p, date) }, Modifier.weight(1f)) { KeyText(tr("Bagikan kartu", "Share card")) }
                }
            }
        }
        if (s.tab != Tab.TOP50 && s.spotifyOn) {
            TextButton({ vm.saveAll(s.shown) }, enabled = !s.saving) { KeyText(tr("Simpan semua di daftar ini ke playlist", "Save this whole list to the playlist"), Juke.Glow) }
        }
        p.why?.let {
            Paper {
                Body(if (p.added != null) tr("Kabarnya sekarang", "How it is doing") else tr("Kenapa yang ini?", "Why this one?"), color = Juke.Cherry, size = 16.sp, bold = true)
                Body(it.text(s.lang), color = Juke.Walnut)
                if (p.added != null) p.verdict?.let { v -> Stamp(v) }
                else if (source?.ready == false) Body(tr("Masih pemanasan, belum prediksi.", "Still warming up, not a prediction yet."), color = Juke.PaperSoft, size = 14.sp)
            }
        }
        p.videoId?.let { YouTube(it) }
        p.coverPage?.let { page ->
            if (rememberCover(p.cover) != null) TextButton({ openUrl(context, page) }) { Body(tr("Sampul: Cover Art Archive, milik pemegang haknya", "Cover: Cover Art Archive, owned by its rights holder"), color = Juke.Soft, size = 13.sp) }
        }
    }
}

/** The official YouTube player, always visible and never playing in the background. */
@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun YouTube(id: String) {
    AndroidView(
        factory = { c -> WebView(c).apply { settings.javaScriptEnabled = true; setBackgroundColor(0xFF0C0605.toInt()) } },
        modifier = Modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(10.dp)),
        update = { w ->
            if (w.tag != id) {
                w.tag = id
                val html = "<html><head><meta name='viewport' content='width=device-width'><meta name='referrer' content='strict-origin-when-cross-origin'>" +
                    "<style>body{margin:0;background:#0c0605}iframe{border:0;width:100vw;height:100vh}</style></head><body>" +
                    "<iframe src='https://www.youtube.com/embed/$id?playsinline=1' referrerpolicy='strict-origin-when-cross-origin' allow='encrypted-media; fullscreen'></iframe></body></html>"
                w.loadDataWithBaseURL("https://${BuildConfig.APPLICATION_ID}/", html, "text/html", "utf-8", null)
            }
        },
        onRelease = { it.destroy() },
    )
}

/* ---------------- Score and time machine ---------------- */

@Composable
private fun tally(t: Tally): String = if (t.of == 0) "-" else tr("${t.right} dari ${t.of}", "${t.right} of ${t.of}")

@Composable
private fun ColumnScope.ScoreList(vm: AppViewModel, s: UiState) {
    val r = s.results
    val score = r?.score
    LazyColumn(Modifier.weight(1f).fillMaxWidth(), contentPadding = androidx.compose.foundation.layout.PaddingValues(10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item {
            Paper {
                Body(tr("Tebakan yang tepat", "Picks that came true"), color = Juke.Cherry, size = 16.sp, bold = true)
                val rows = listOf(
                    tr("A, calon hit", "A, next hits") to (score?.hits ?: Tally()),
                    tr("Aturan sederhana", "Simple rule") to (score?.baseline ?: Tally()),
                    "B, underground Indonesia" to (score?.undergroundId ?: Tally()),
                    "C, underground global" to (score?.undergroundGlobal ?: Tally()),
                    tr("D, temuan sendiri", "D, my finds") to (score?.mine ?: Tally()),
                )
                rows.forEach { (name, t) ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Body(name, color = Juke.Walnut)
                        Body(tally(t), color = Juke.Walnut, bold = true)
                    }
                }
                Body(
                    if (score == null || score.closedDays == 0) tr("Angka muncul setelah daftar pertama berumur 28 hari.", "Numbers appear once the first list is 28 days old.")
                    else tr("Dari ${score.closedDays} hari yang sudah selesai dinilai.", "From ${score.closedDays} days that have been fully judged."),
                    color = Juke.PaperSoft, size = 14.sp,
                )
            }
        }
        val days = r?.days.orEmpty().reversed()
        if (days.isEmpty()) {
            item {
                val d = s.day
                Body(
                    tr("Mesin waktu masih kosong. Daftar mulai dikunci setelah data 28 hari terkumpul", "The time machine is empty. Lists are locked once 28 days of data are saved") +
                        (if (d != null) tr(" (sekarang ${d.daysSaved}).", " (${d.daysSaved} so far).") else "."),
                    Modifier.padding(8.dp),
                )
            }
        }
        items(days, key = { it.date }) { d ->
            val right = d.results.values.count { it.state == "right" }
            val wrong = d.results.values.count { it.state == "wrong" }
            val open = d.results.values.count { it.state == "open" }
            Row(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(5.dp)).background(Juke.Cream).clickable(enabled = !s.pastLoading, role = Role.Button) { vm.openPast(d.date) }.heightIn(min = 52.dp).padding(horizontal = 14.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(Fmt.date(d.date, s.lang).orEmpty(), color = Juke.Walnut, fontFamily = FontTyped, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                Body(
                    if (open > 0) tr("✓ $right  ·  menunggu $open", "✓ $right  ·  $open waiting") else "✓ $right  ✕ $wrong",
                    color = Juke.Cherry, size = 14.sp, bold = true,
                )
            }
        }
    }
}

@Composable
private fun HowPane(modifier: Modifier) {
    Column(modifier.fillMaxWidth().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Paper {
            Body(tr("Cara menilai", "How picks are judged"), color = Juke.Cherry, size = 17.sp, bold = true)
            Body(tr("A tepat kalau lagunya masuk Top 50 kita dalam 28 hari.", "An A pick is right if the song enters our Top 50 within 28 days."), color = Juke.Walnut)
            Body(tr("B dan C tepat kalau rata-rata pendengar artisnya naik jadi 1,5 kali atau lebih dalam 28 hari berikutnya.", "B and C picks are right if the artist averages at least 1.5 times the listeners over the next 28 days."), color = Juke.Walnut)
            Body(tr("D dinilai dengan aturan yang sama, 28 hari sejak kamu menambahkannya. Lagu yang waktu itu sudah di Top 50 tidak dihitung.", "D is judged by the same rules, for 28 days from when you added it. Songs already in the Top 50 by then don't count."), color = Juke.Walnut)
            Body(tr("Daftar yang sudah terbit dikunci dan tidak pernah diubah.", "A published list is locked and never changed."), color = Juke.Walnut)
            Body(tr("\"Aturan sederhana\" mengambil lagu yang paling dekat di bawah Top 50. Mesin ini harus mengalahkannya.", "The \"simple rule\" takes the songs closest below the Top 50. This engine has to beat it."), color = Juke.PaperSoft, size = 14.sp)
        }
    }
}

/* ---------------- Settings ---------------- */

@Composable
private fun Toggle(title: String, note: String, on: Boolean, enabled: Boolean = true, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Column(Modifier.weight(1f)) {
            Body(title, color = Juke.Walnut, bold = true)
            Body(note, color = Juke.PaperSoft, size = 13.5.sp)
        }
        Switch(on, onChange, enabled = enabled, colors = SwitchDefaults.colors(checkedTrackColor = Juke.Cherry, checkedThumbColor = Juke.Cream, uncheckedThumbColor = Juke.PaperSoft, uncheckedTrackColor = Juke.Lit, uncheckedBorderColor = Juke.PaperSoft))
    }
}

@Composable
private fun ColumnScope.SettingsList(vm: AppViewModel, s: UiState, big: Boolean) {
    val context = LocalContext.current
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ok -> if (ok) vm.notify(true) else vm.notifyRefused() }
    var id by remember(s.spotifyId) { mutableStateOf(s.spotifyId) }
    Column(Modifier.weight(1f).fillMaxWidth().imePadding().verticalScroll(rememberScrollState()).padding(10.dp), verticalArrangement = Arrangement.spacedBy(9.dp)) {
        TextSizeSlider(s.textScale, vm::textScale, Modifier.fillMaxWidth().padding(horizontal = 6.dp))
        Paper {
            Toggle(tr("Notifikasi pukul 09.00 WIB", "Notification at 09.00 WIB"), tr("Saat daftar baru sudah ada. Bisa terlambat beberapa menit.", "When the new list is in. It can be a few minutes late."), s.notify) { on ->
                if (on && Build.VERSION.SDK_INT >= 33) ask.launch(Manifest.permission.POST_NOTIFICATIONS) else vm.notify(on)
            }
            Body(tr("Widget: tekan lama layar utama, pilih Widget, lalu Musicallibration.", "Widget: press and hold the home screen, choose Widgets, then Musicallibration."), color = Juke.PaperSoft, size = 13.5.sp)
        }
        Paper {
            var sheet by remember(s.findsSheet) { mutableStateOf(s.findsSheet) }
            Body(tr("Temuan sendiri", "My finds"), color = Juke.Cherry, size = 16.sp, bold = true)
            Body(tr("Catat lagu atau artis temuanmu di Google Sheet. Tempel link-nya di sini supaya tombol Tambah temuan membukanya.", "Write down the songs or artists you find in your Google Sheet. Paste its link here, so the Add a find button opens it."), color = Juke.Walnut)
            OutlinedTextField(
                sheet, { sheet = it }, Modifier.fillMaxWidth(), singleLine = true, label = { Text(tr("Link Google Sheet", "Google Sheet link"), fontFamily = FontBody) },
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, autoCorrectEnabled = false, keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedTextColor = Juke.Walnut, unfocusedTextColor = Juke.Walnut, focusedLabelColor = Juke.Cherry, unfocusedLabelColor = Juke.PaperSoft,
                    focusedBorderColor = Juke.Cherry, unfocusedBorderColor = Juke.PaperSoft, cursorColor = Juke.Cherry,
                ),
            )
            Key({ vm.findsSheet(sheet) }, Modifier.fillMaxWidth(), color = Juke.Lit, enabled = sheet.trim() != s.findsSheet) { KeyText(tr("Simpan link", "Save link")) }
        }
        Paper {
            Body(tr("Simpan ke playlist Spotify", "Save to a Spotify playlist"), color = Juke.Cherry, size = 16.sp, bold = true)
            if (s.spotifyOn) {
                Body(tr("Tersambung. Lagu masuk ke playlist pribadi \"Musicallibration\".", "Connected. Songs go into your private \"Musicallibration\" playlist."), color = Juke.Walnut)
                Toggle(tr("Simpan 10 calon hit tiap hari", "Save the 10 next hits every day"), tr("Saat kamu membuka aplikasi dan daftarnya baru.", "When you open the app and the list is new."), s.spotifyAuto, onChange = vm::spotifyAuto)
                Key(vm::spotifyOff, Modifier.fillMaxWidth(), color = Juke.Lit) { KeyText(tr("Putuskan Spotify", "Disconnect Spotify")) }
            } else {
                Body(
                    tr(
                        "1. Buka dasbor Spotify Developer dan buat aplikasi baru. Centang Web API.\n2. Isi Redirect URI dengan alamat di bawah.\n3. Salin Client ID ke sini, lalu sambungkan.",
                        "1. Open the Spotify Developer dashboard and create an app. Tick Web API.\n2. Use the address below as its Redirect URI.\n3. Copy the Client ID here, then connect.",
                    ),
                    color = Juke.Walnut,
                )
                Body(Spotify.REDIRECT, color = Juke.Cherry, size = 14.sp, bold = true)
                val copied = tr("Redirect URI tersalin.", "Redirect URI copied.")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Key({
                        (context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("Redirect URI", Spotify.REDIRECT))
                        vm.say(copied)
                    }, Modifier.weight(1f), color = Juke.Lit) { KeyText(tr("Salin alamat", "Copy address")) }
                    Key({ openUrl(context, "https://developer.spotify.com/dashboard") }, Modifier.weight(1f), color = Juke.Lit) { KeyText(tr("Buka dasbor", "Open dashboard")) }
                }
                OutlinedTextField(
                    id, { id = it }, Modifier.fillMaxWidth(), singleLine = true, label = { Text("Client ID", fontFamily = FontBody) },
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, autoCorrectEnabled = false, keyboardType = KeyboardType.Ascii, imeAction = ImeAction.Done),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedTextColor = Juke.Walnut, unfocusedTextColor = Juke.Walnut, focusedLabelColor = Juke.Cherry, unfocusedLabelColor = Juke.PaperSoft,
                        focusedBorderColor = Juke.Cherry, unfocusedBorderColor = Juke.PaperSoft, cursorColor = Juke.Cherry,
                    ),
                )
                Key({
                    vm.spotifyId(id)
                    vm.spotifyLoginUrl()?.let { openUrl(context, it) }
                }, Modifier.fillMaxWidth(), color = Juke.Amber, enabled = id.isNotBlank()) { KeyText(tr("Sambungkan Spotify", "Connect Spotify")) }
                Body(tr("Butuh Spotify Premium. Login dilakukan di halaman Spotify dan tersimpan hanya di ponsel ini.", "Needs Spotify Premium. You sign in on Spotify's own page, and it is stored only on this phone."), color = Juke.PaperSoft, size = 13.5.sp)
            }
        }
        Paper {
            val u = s.update
            Body(tr("Versi ${BuildConfig.VERSION_NAME}", "Version ${BuildConfig.VERSION_NAME}"), color = Juke.Walnut, bold = true)
            u.info?.let {
                Body(tr("Versi ${it.version} tersedia.", "Version ${it.version} is available."), color = Juke.Cherry, bold = true)
                if (it.notes.isNotBlank()) Body(it.notes, color = Juke.PaperSoft, size = 14.sp)
            }
            u.progress?.let { LinearProgressIndicator({ it }, Modifier.fillMaxWidth(), color = Juke.Cherry, trackColor = Juke.Lit) }
            if (u.info != null) {
                Key(vm::downloadUpdate, Modifier.fillMaxWidth(), color = Juke.Amber, enabled = u.progress == null) { KeyText(if (u.downloaded != null) tr("Instal", "Install") else tr("Unduh dan instal", "Download and install")) }
            } else {
                Key({ vm.checkUpdate(manual = true) }, Modifier.fillMaxWidth(), color = Juke.Lit, enabled = !u.checking) { KeyText(tr("Cek pembaruan", "Check for updates")) }
            }
            Key({ vm.refresh(manual = true) }, Modifier.fillMaxWidth(), color = Juke.Lit, enabled = !s.loading) { KeyText(tr("Muat ulang daftar", "Reload the lists")) }
        }
        if (!big) AboutCard()
    }
}

@Composable
private fun AboutPane(modifier: Modifier) {
    Column(modifier.fillMaxWidth().verticalScroll(rememberScrollState())) { AboutCard() }
}

@Composable
private fun AboutCard() {
    val context = LocalContext.current
    Paper {
        Body(tr("Dari mana datanya", "Where the data comes from"), color = Juke.Cherry, size = 16.sp, bold = true)
        Body(tr("Jumlah pendengar: ListenBrainz (CC0). Data artis: MusicBrainz (CC0), genre dari MusicBrainz (CC BY-NC-SA).", "Listener counts: ListenBrainz (CC0). Artist data: MusicBrainz (CC0), genres from MusicBrainz (CC BY-NC-SA)."), color = Juke.Walnut, size = 14.sp)
        Body(tr("Kurator: KEXP, Pop Hari Ini, ParaPOP, Whiteboard Journal, Musikeras, Sound Corners, Bandcamp Daily.", "Curators: KEXP, Pop Hari Ini, ParaPOP, Whiteboard Journal, Musikeras, Sound Corners, Bandcamp Daily."), color = Juke.Walnut, size = 14.sp)
        Body(tr("Spotify dan YouTube Music hanya tautan. Angkanya tidak dipakai untuk memilih lagu.", "Spotify and YouTube Music are links only. Their numbers are never used to pick songs."), color = Juke.Walnut, size = 14.sp)
        Body(tr("Font: Limelight, Courier Prime, Barlow (OFL).", "Fonts: Limelight, Courier Prime, Barlow (OFL)."), color = Juke.PaperSoft, size = 13.5.sp)
        Body("Vibe-coded by Snorbro", color = Juke.Walnut, bold = true)
        TextButton({ openUrl(context, "https://www.instagram.com/angga_80s") }) { KeyText("Instagram @angga_80s", Juke.Cherry) }
    }
}
