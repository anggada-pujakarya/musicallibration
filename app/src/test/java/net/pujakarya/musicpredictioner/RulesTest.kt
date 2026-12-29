package net.pujakarya.musicpredictioner

import net.pujakarya.musicpredictioner.daily.Daily
import net.pujakarya.musicpredictioner.data.AppJson
import net.pujakarya.musicpredictioner.data.Day
import net.pujakarya.musicpredictioner.data.Lane
import net.pujakarya.musicpredictioner.data.SongMatch
import net.pujakarya.musicpredictioner.data.SpArtist
import net.pujakarya.musicpredictioner.data.SpTrack
import net.pujakarya.musicpredictioner.data.Updater
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.OffsetDateTime
import java.time.ZonedDateTime

class RulesTest {
    private fun track(name: String, vararg by: String) = SpTrack("spotify:track:x", name, by.map { SpArtist(it) })

    @Test
    fun onlyTheSameSongByTheSameArtistIsSavedWithoutAsking() {
        assertTrue(SongMatch.same("Garam & Madu", "Tenxi, Jemsii & Naykilla", track("garam & madu", "Naykilla", "Tenxi")))
        assertTrue(SongMatch.same("Love (feat. X)", "Björk", track("Love", "Bjork")))
        assertFalse(SongMatch.same("Garam & Madu", "Tenxi", track("Garam & Madu (Remix)", "Tenxi")))
        assertFalse(SongMatch.same("Garam & Madu", "Tenxi", track("Garam & Madu", "Cover Band")))
        assertFalse(SongMatch.same("Home", "Reality Club", track("Home", "Club")))
        assertTrue(SongMatch.same("Senja", "Maliq & D'Essentials", track("Senja", "Maliq & D’Essentials")))
    }

    @Test
    fun listOpensAtNineInJakarta() {
        val d = Day(date = "2027-01-14", visibleFrom = "2027-01-14T09:00:00+07:00")
        assertFalse(d.visible(OffsetDateTime.parse("2027-01-14T01:59:59Z")))
        assertTrue(d.visible(OffsetDateTime.parse("2027-01-14T02:00:00Z")))
        assertTrue(d.copy(visibleFrom = "?").visible(OffsetDateTime.parse("2027-01-14T00:00:00Z")))
    }

    @Test
    fun alarmIsTheNextNineOclockWib() {
        assertEquals("2027-01-14T09:01+07:00[Asia/Jakarta]", Daily.next(ZonedDateTime.parse("2027-01-14T08:59:00+07:00[Asia/Jakarta]")).toString())
        assertEquals("2027-01-15T09:01+07:00[Asia/Jakarta]", Daily.next(ZonedDateTime.parse("2027-01-14T09:01:00+07:00[Asia/Jakarta]")).toString())
        assertEquals("2027-01-15T09:01+07:00[Asia/Jakarta]", Daily.next(ZonedDateTime.parse("2027-01-14T20:00:00Z")).toString())
    }

    @Test
    fun readsTheEnginesListAndSurvivesUnknownOrMissingFields() {
        val raw = """{"schema":1,"date":"2027-01-14","visible_from":"2027-01-14T09:00:00+07:00","days_saved":28,"ready":true,"new_field":[1],
            "hits":[{"code":"A1","artist":"Up","song":"Naik","rec":"r","cover":"https://coverartarchive.org/release/abc/front-250","why":{"en":"e","id":"i"},
            "links":{"spotify":{"url":"https://open.spotify.com/search/x","exact":false},"ytmusic":{"url":"https://music.youtube.com/watch?v=abcdefghijk","exact":true}},"line":[1,2.5],"genre":null}],
            "mine":[{"code":"D2","artist":"Dongker","added":"2026-12-29","verdict":{"state":"already","on":null}}],
            "chart":[{"rank":1,"artist":"S","song":"T","rec":"q","listeners":12}]}"""
        val d = AppJson.decodeFromString(Day.serializer(), raw)
        val a1 = d.hits.single()
        assertEquals("abcdefghijk", a1.videoId)
        assertEquals("https://musicbrainz.org/release/abc", a1.coverPage)
        assertNull(a1.genre)
        assertEquals("1", d.chart.single().label)
        assertEquals("already", d.lane(Lane.D).single().verdict?.state)
        assertTrue(Day().lane(Lane.D).isEmpty())
    }

    @Test
    fun versionNumbersMatchTheReleaseWorkflow() = assertEquals(10203, Updater.codeFromVersion("v1.2.3"))
}
