package net.pujakarya.musicpredictioner.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import net.pujakarya.musicpredictioner.data.Bi
import java.text.NumberFormat
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

enum class Lang { ID, EN }

val LocalLang = staticCompositionLocalOf { Lang.ID }

/** Inline bilingual string: tr("Pilihan", "Picks"). Switches instantly with the ID|EN button. */
@Composable
@ReadOnlyComposable
fun tr(id: String, en: String): String = if (LocalLang.current == Lang.EN) en else id

fun Bi.text(lang: Lang): String = if (lang == Lang.EN) en.ifBlank { id } else id.ifBlank { en }

object Fmt {
    private val ID: Locale = Locale.forLanguageTag("id-ID")
    private fun loc(l: Lang): Locale = if (l == Lang.EN) Locale.UK else ID

    fun int(n: Int, l: Lang): String = NumberFormat.getIntegerInstance(loc(l)).format(n)

    fun one(x: Float, l: Lang): String = NumberFormat.getNumberInstance(loc(l)).apply { maximumFractionDigits = 1 }.format(x)

    /** "2026-11-27" becomes "27 Nov 2026". A release known only by year or month keeps what is known. */
    fun date(s: String?, l: Lang): String? {
        if (s.isNullOrBlank()) return null
        return runCatching { LocalDate.parse(s).format(DateTimeFormatter.ofPattern("d MMM yyyy", loc(l))) }.getOrDefault(s)
    }

    fun shortDay(d: LocalDate, l: Lang): String = d.format(DateTimeFormatter.ofPattern("d MMM", loc(l)))
}

/** The filter's names for the genre families the engine sends. */
fun genreName(key: String?, l: Lang): String = when (key) {
    "dangdut" -> "Dangdut"
    "metal" -> "Metal"
    "punk" -> if (l == Lang.EN) "Punk, emo" else "Punk, emo"
    "hiphop" -> "Hip hop"
    "electronic" -> if (l == Lang.EN) "Electronic" else "Elektronik"
    "jazzsoul" -> "Jazz, soul"
    "folk" -> if (l == Lang.EN) "Folk, acoustic" else "Folk, akustik"
    "indie" -> "Indie"
    "rock" -> "Rock"
    "pop" -> "Pop"
    else -> if (l == Lang.EN) "No genre yet" else "Belum ada genre"
}
