package net.pujakarya.musicpredictioner.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.time.OffsetDateTime

val AppJson = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    coerceInputValues = true
    isLenient = true
}

@Serializable
data class Bi(val id: String = "", val en: String = "")

@Serializable
data class SongLink(val url: String = "", val exact: Boolean = false)

@Serializable
data class SongLinks(val spotify: SongLink = SongLink(), val ytmusic: SongLink = SongLink())

/** One title strip: a daily pick (A, B or C), one of your own finds (D) or a line of the Indonesia top 50. */
@Serializable
data class Pick(
    val code: String = "",
    val artist: String = "",
    val song: String? = null,
    val rec: String? = null,
    val cover: String? = null,
    @SerialName("first_release") val firstRelease: String? = null,
    val why: Bi? = null,
    val links: SongLinks = SongLinks(),
    val curators: List<String> = emptyList(),
    val line: List<Float> = emptyList(),
    @SerialName("artist_id") val artistId: String? = null,
    val genre: String? = null,
    @SerialName("lifetime_listeners") val lifetime: Int? = null,
    val rank: Int? = null,
    val listeners: Int? = null,
    /** Only on your own finds: the day the engine first saw it, and how it is doing. */
    val added: String? = null,
    val verdict: Verdict? = null,
) {
    /** What the strip shows as its code: "A1", or "#12" in the top 50. */
    val label: String get() = code.ifBlank { rank?.toString() ?: "-" }
    val key: String get() = label + "|" + (rec ?: artist)

    /** The cover's own page, credited next to every cover we show. */
    val coverPage: String? get() = cover?.substringAfter("/release/", "")?.substringBefore("/")?.takeIf { it.isNotBlank() }?.let { "https://musicbrainz.org/release/$it" }
    val videoId: String? get() = links.ytmusic.takeIf { it.exact }?.url?.let { Regex("[?&]v=([\\w-]{11})").find(it)?.groupValues?.get(1) }
}

@Serializable
data class Day(
    val date: String = "",
    @SerialName("visible_from") val visibleFrom: String = "",
    @SerialName("days_saved") val daysSaved: Int = 0,
    @SerialName("days_needed") val daysNeeded: Int = 28,
    val ready: Boolean = false,
    @SerialName("line_from") val lineFrom: String? = null,
    val hits: List<Pick> = emptyList(),
    @SerialName("underground_id") val undergroundId: List<Pick> = emptyList(),
    @SerialName("underground_global") val undergroundGlobal: List<Pick> = emptyList(),
    val chart: List<Pick> = emptyList(),
    val mine: List<Pick> = emptyList(),
) {
    fun lane(l: Lane): List<Pick> = when (l) {
        Lane.A -> hits
        Lane.B -> undergroundId
        Lane.C -> undergroundGlobal
        Lane.D -> mine
    }

    /** True once 09:00 WIB has passed. A list with an unreadable time is shown rather than hidden forever. */
    fun visible(now: OffsetDateTime): Boolean = runCatching { !now.isBefore(OffsetDateTime.parse(visibleFrom)) }.getOrDefault(true)
}

/** D holds the finds you add yourself. They are judged one by one, so a past day has none. */
enum class Lane { A, B, C, D }

@Serializable
data class Verdict(val state: String = "open", val on: String? = null, val times: Double? = null)

@Serializable
data class JudgedDay(val date: String = "", val closed: Boolean = false, val results: Map<String, Verdict> = emptyMap())

@Serializable
data class Tally(val right: Int = 0, val of: Int = 0)

@Serializable
data class Score(
    @SerialName("closed_days") val closedDays: Int = 0,
    val hits: Tally = Tally(),
    @SerialName("underground_id") val undergroundId: Tally = Tally(),
    @SerialName("underground_global") val undergroundGlobal: Tally = Tally(),
    val baseline: Tally = Tally(),
    val mine: Tally = Tally(),
)

@Serializable
data class Results(val score: Score = Score(), val days: List<JudgedDay> = emptyList())

@Serializable
data class GhAsset(
    val name: String = "",
    @SerialName("browser_download_url") val url: String = "",
    val size: Long = 0,
)

@Serializable
data class GhRelease(
    @SerialName("tag_name") val tag: String = "",
    val body: String? = null,
    val assets: List<GhAsset> = emptyList(),
)
