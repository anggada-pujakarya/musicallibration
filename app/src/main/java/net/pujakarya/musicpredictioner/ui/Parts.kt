package net.pujakarya.musicpredictioner.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import net.pujakarya.musicpredictioner.data.Lane
import net.pujakarya.musicpredictioner.data.Pick
import net.pujakarya.musicpredictioner.data.Verdict
import java.time.LocalDate

@Composable
fun Body(text: String, modifier: Modifier = Modifier, color: Color = Juke.Cream, size: TextUnit = 15.sp, bold: Boolean = false, align: TextAlign? = null) {
    Text(text, modifier, color = color, fontSize = size, lineHeight = size * 1.35f, fontFamily = FontBody, fontWeight = if (bold) FontWeight.Bold else FontWeight.Medium, textAlign = align)
}

/** The glowing arch that holds a rack of strips. */
@Composable
fun Arch(modifier: Modifier = Modifier, big: Boolean, content: @Composable ColumnScope.() -> Unit) {
    val r = if (big) 120.dp else 88.dp
    val outer = RoundedCornerShape(topStart = r, topEnd = r, bottomStart = 22.dp, bottomEnd = 22.dp)
    val inner = RoundedCornerShape(topStart = r - 14.dp, topEnd = r - 14.dp, bottomStart = 11.dp, bottomEnd = 11.dp)
    Box(
        modifier
            .shadow(18.dp, outer, ambientColor = Juke.Amber, spotColor = Juke.Amber)
            .background(Juke.Night, outer)
            .border(6.dp, Juke.Amber, outer)
            .padding(13.dp),
    ) {
        Column(Modifier.fillMaxSize().clip(inner).border(3.dp, Juke.CherryTube, inner).padding(3.dp), content = content)
    }
}

@Composable
fun Marquee(sub: String, big: Boolean, end: @Composable () -> Unit = {}) {
    Column(Modifier.fillMaxWidth().padding(start = 40.dp, end = 40.dp, top = if (big) 16.dp else 12.dp, bottom = 8.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        BoxWithConstraints(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            // The name always stays on one line: its size follows the width of the arch, not the phone's font size.
            val name = with(LocalDensity.current) { minOf(maxWidth / 11f, if (big) 30.dp else 23.dp).toSp() }
            Text("Musicallibration", color = Juke.Glow, fontFamily = FontMarquee, fontSize = name, lineHeight = name * 1.2f, maxLines = 1, softWrap = false)
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Body(sub, Modifier.weight(1f, fill = false), Juke.Soft, 13.sp, align = TextAlign.Center)
            end()
        }
    }
}

/** A chunky jukebox key. */
@Composable
fun Key(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    color: Color = Juke.Cream,
    edge: Color = Juke.KeyEdge,
    pressed: Boolean = false,
    enabled: Boolean = true,
    height: Dp = 52.dp,
    side: Dp = 8.dp,
    content: @Composable RowScope.() -> Unit,
) {
    val shape = RoundedCornerShape(12.dp)
    Box(modifier.heightIn(min = height + 5.dp)) {
        if (!pressed) Box(Modifier.matchParentSize().padding(top = 5.dp).background(edge, shape))
        Row(
            Modifier
                .fillMaxWidth()
                .then(if (pressed) Modifier.offset(y = 4.dp).shadow(10.dp, shape, ambientColor = Juke.Amber, spotColor = Juke.Amber) else Modifier)
                .clip(shape)
                .background(if (enabled) color else Juke.KeyEdge)
                .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
                .heightIn(min = height)
                .padding(horizontal = side, vertical = 6.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
            content = content,
        )
    }
}

@Composable
fun KeyText(text: String, color: Color = Juke.Walnut, size: TextUnit = 15.sp) =
    Text(text, color = color, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = size, lineHeight = size * 1.15f, textAlign = TextAlign.Center)

@Composable
fun LaneKeys(lane: Lane, lanes: List<Lane>, onLane: (Lane) -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val narrow = maxWidth < 125.dp * lanes.size       // then the letter goes on top
        val gap = if (narrow) 6.dp else 8.dp
        // "Underground" never breaks in the middle: its size follows the width of a key, not only the phone's font size.
        val small = with(LocalDensity.current) { minOf(12.sp.toPx(), ((maxWidth - gap * (lanes.size - 1)) / lanes.size - 10.dp).toPx() / 6.3f).toSp() }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(gap)) {
            lanes.forEach { l ->
                val on = l == lane
                val ink = if (on) Juke.Cream else Juke.Walnut
                val name = when (l) {
                    Lane.A -> tr("Calon hit", "Next hits")
                    Lane.B -> "Underground Indonesia"
                    Lane.C -> "Underground global"
                    Lane.D -> tr("Temuan sendiri", "My finds")
                }
                Key({ onLane(l) }, Modifier.weight(1f), color = if (on) Juke.lane(l) else Juke.Cream, pressed = on, height = if (narrow) 72.dp else 56.dp, side = if (narrow) 4.dp else 8.dp) {
                    if (narrow) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Text(l.name, color = ink, fontFamily = FontMarquee, fontSize = 21.sp, lineHeight = 24.sp)
                            Text(name, color = ink, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = small, lineHeight = small * 1.17f, textAlign = TextAlign.Center)
                        }
                    } else {
                        Text(l.name, color = ink, fontFamily = FontMarquee, fontSize = 27.sp, lineHeight = 30.sp)
                        Text(name, Modifier.padding(start = 7.dp), color = ink, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = 13.sp, lineHeight = 15.sp)
                    }
                }
            }
        }
    }
}

@Composable
private fun StripButton(text: String, label: String, filled: Boolean, width: Dp, onClick: () -> Unit) {
    val shape = RoundedCornerShape(4.dp)
    Box(
        Modifier
            .size(width, 44.dp)
            .clip(shape)
            .then(if (filled) Modifier.background(Juke.Walnut) else Modifier.border(2.dp, Juke.Walnut, shape))
            .clickable(role = Role.Button, onClick = onClick)
            .semantics { contentDescription = label },
        contentAlignment = Alignment.Center,
    ) {
        Text(text, Modifier.clearAndSetSemantics {}, color = if (filled) Juke.Cream else Juke.Walnut, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = 14.sp, maxLines = 1)
    }
}

/** One pick, printed like a jukebox title strip. */
@Composable
fun TitleStrip(p: Pick, color: Color, lit: Boolean, verdict: Verdict?, onOpen: () -> Unit, onSpotify: () -> Unit, onYt: () -> Unit) {
    val lang = LocalLang.current
    val shape = RoundedCornerShape(5.dp)
    Row(
        Modifier
            .fillMaxWidth()
            .height(IntrinsicSize.Min)
            .then(if (lit) Modifier.shadow(12.dp, shape, ambientColor = Juke.Amber, spotColor = Juke.Amber) else Modifier)
            .clip(shape)
            .background(if (lit) Juke.Lit else Juke.Cream)
            .then(if (lit) Modifier.border(2.dp, Juke.Amber, shape) else Modifier)
            .selectable(selected = lit, role = Role.Button, onClick = onOpen),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.fillMaxHeight().widthIn(min = 44.dp).background(color).padding(horizontal = 6.dp), contentAlignment = Alignment.Center) {
            Text(p.label, color = Juke.Cream, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = 18.sp)
        }
        Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
            Text(
                p.song ?: p.artist, Modifier.padding(start = 9.dp, end = 6.dp, bottom = 4.dp), color = Juke.Walnut,
                fontFamily = FontTyped, fontWeight = FontWeight.Bold, fontSize = strip(14.5f), lineHeight = strip(16.5f),
            )
            Column(Modifier.fillMaxWidth().padding(end = 8.dp)) {
                Box(Modifier.fillMaxWidth().height(2.dp).background(color))
                Text(
                    if (p.song != null) p.artist else tr("Lagunya belum terdata", "Song not listed yet"), Modifier.padding(horizontal = 9.dp, vertical = 3.dp), color = color,
                    fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = strip(13f), lineHeight = strip(15.5f),
                )
                Box(Modifier.fillMaxWidth().height(2.dp).background(color))
            }
            val date = Fmt.date(p.firstRelease, lang)
            val note = listOfNotNull(
                p.added?.let { tr("Ditambahkan ", "Added ") + Fmt.date(it, lang) },
                p.genre?.let { genreName(it, lang) },
                date?.let { tr("Rilis $it", "Released $it") },
                p.lifetime?.let { Fmt.int(it, lang) + tr(" pendengar", " listeners") },
                p.listeners?.takeIf { p.rank != null }?.let { Fmt.int(it, lang) + tr(" pendengar harian, 7 hari", " daily listeners, 7 days") },
            ).joinToString("  ·  ")
            if (note.isNotBlank()) {
                Text(note, Modifier.padding(start = 9.dp, end = 6.dp, top = 4.dp), color = Juke.PaperSoft, fontFamily = FontBody, fontWeight = FontWeight.Medium, fontSize = strip(12.5f), lineHeight = strip(15f))
            }
            if (verdict != null) Stamp(verdict, Modifier.padding(start = 9.dp, top = 4.dp))
        }
        Row(Modifier.padding(end = 6.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            val name = listOfNotNull(p.song, p.artist).joinToString(", ")
            StripButton("Spotify", tr("Buka $name di Spotify", "Open $name in Spotify"), true, 64.dp, onSpotify)
            StripButton("YT", tr("Buka $name di YouTube Music", "Open $name in YouTube Music"), false, 44.dp, onYt)
        }
    }
}

@Composable
fun Stamp(v: Verdict, modifier: Modifier = Modifier) {
    val (text, color) = when (v.state) {
        "right" -> tr("✓ TEPAT", "✓ RIGHT") to Color(0xFF0D5A60)
        "wrong" -> tr("✕ MELESET", "✕ MISSED") to Juke.Cherry
        "open" -> tr("… MENUNGGU", "… WAITING") to Juke.PaperSoft
        "already" -> tr("SUDAH DI TOP 50", "ALREADY IN TOP 50") to Juke.PaperSoft
        else -> tr("DATA KURANG", "NOT ENOUGH DATA") to Juke.PaperSoft
    }
    Text(
        text, modifier.border(2.dp, color, RoundedCornerShape(3.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
        color = color, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = 12.sp,
    )
}

/** Daily listeners as one climbing line: faint dots are the real days, the line is their 3-day average. Tap a day to read it. */
@Composable
fun ClimbLine(values: List<Float>, from: String?, modifier: Modifier = Modifier) {
    val lang = LocalLang.current
    val start = remember(from) { from?.let { runCatching { LocalDate.parse(it) }.getOrNull() } }
    var chosen by remember(values) { mutableStateOf<Int?>(null) }
    val n = values.size
    if (n < 2) return
    val smooth = remember(values) { values.indices.map { i -> values.subList(maxOf(0, i - 1), minOf(n, i + 2)).average().toFloat() } }
    val top = maxOf(values.max(), 1f)
    val i = chosen ?: (n - 1)
    val day = start?.plusDays(i.toLong())?.let { Fmt.shortDay(it, lang) }
    val reading = Fmt.one(values[i], lang) + tr(" pendengar", " listeners") + (day?.let { ", $it" } ?: "")
    Column(modifier.fillMaxWidth()) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Body(tr("Pendengar per hari", "Listeners a day"), color = Juke.Soft, size = 13.sp)
            Body(reading, color = Juke.Cream, size = 14.sp, bold = true)
        }
        Canvas(
            Modifier
                .fillMaxWidth()
                .height(96.dp)
                .padding(vertical = 8.dp)
                .semantics { contentDescription = reading }
                .pointerInput(values) {
                    detectTapGestures { o -> chosen = ((o.x / size.width) * (n - 1) + 0.5f).toInt().coerceIn(0, n - 1) }
                },
        ) {
            val pad = 6.dp.toPx()
            fun x(k: Int) = pad + (size.width - 2 * pad) * k / (n - 1)
            fun y(v: Float) = size.height - pad - (size.height - 2 * pad) * v / top
            drawLine(Color(0x33FFF4DC), Offset(0f, y(0f)), Offset(size.width, y(0f)), 1.dp.toPx())
            values.forEachIndexed { k, v -> drawCircle(Color(0x66FFF4DC), 2.dp.toPx(), Offset(x(k), y(v))) }
            val path = Path().apply { smooth.forEachIndexed { k, v -> if (k == 0) moveTo(x(k), y(v)) else lineTo(x(k), y(v)) } }
            drawPath(path, Juke.Amber, style = Stroke(2.5.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
            if (chosen != null) drawLine(Color(0x55FFF4DC), Offset(x(i), 0f), Offset(x(i), size.height), 1.dp.toPx())
            val at = Offset(x(i), y(if (chosen == null) smooth[i] else values[i]))
            drawCircle(Juke.Black, 7.dp.toPx(), at)
            drawCircle(Juke.Amber, 5.dp.toPx(), at)
        }
        if (start != null) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Body(Fmt.shortDay(start, lang), color = Juke.Soft, size = 12.sp)
                Body(Fmt.shortDay(start.plusDays((n - 1).toLong()), lang), color = Juke.Soft, size = 12.sp)
            }
        }
    }
}

/** The cover when there is one, otherwise our own printed tile, with a record peeking out. */
@Composable
fun Sleeve(p: Pick, color: Color, size: Dp, modifier: Modifier = Modifier) {
    val cover = rememberCover(p.cover)
    Box(modifier.size(width = size * 1.42f, height = size)) {
        Record(color, Modifier.align(Alignment.CenterEnd).size(size * 0.96f))
        Box(Modifier.size(size).shadow(8.dp, RoundedCornerShape(4.dp)).clip(RoundedCornerShape(4.dp)).background(color)) {
            if (cover != null) {
                Image(cover, tr("Sampul ${p.song ?: p.artist}", "Cover of ${p.song ?: p.artist}"), Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            } else {
                TileArt(p.label)
            }
        }
    }
}

@Composable
private fun BoxScope.TileArt(label: String) {
    Canvas(Modifier.fillMaxSize()) {
        for (k in 1..4) drawCircle(Color(0x1FFFF4DC), size.width * 0.22f * k, Offset(size.width, size.height), style = Stroke(6.dp.toPx()))
    }
    Text(label, Modifier.align(Alignment.TopStart).padding(12.dp), color = Color(0xFFFFD98A), fontFamily = FontMarquee, fontSize = 46.sp)
}

@Composable
private fun Record(color: Color, modifier: Modifier) {
    Canvas(modifier) {
        val r = size.minDimension / 2
        drawCircle(Juke.Black, r)
        for (k in listOf(.88f, .76f, .64f, .52f)) drawCircle(Color(0xFF3A2620), r * k, style = Stroke(1.dp.toPx()))
        drawCircle(color, r * .36f)
        drawCircle(Juke.Cream, r * .06f)
    }
}

@Composable
fun TextSizeSlider(value: Float, onChange: (Float) -> Unit, modifier: Modifier = Modifier) {
    val label = tr("Ukuran teks", "Text size")
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Body("A", color = Juke.Glow, size = 13.sp, bold = true)
        Slider(
            value, onChange, Modifier.weight(1f).semantics { contentDescription = label }, valueRange = 0.85f..1.4f,
            colors = SliderDefaults.colors(thumbColor = Juke.Amber, activeTrackColor = Juke.Amber, inactiveTrackColor = Juke.PaperSoft),
        )
        Body("A", color = Juke.Glow, size = 21.sp, bold = true)
    }
}

@Composable
fun LangButton(lang: Lang, onLang: (Lang) -> Unit) {
    val other = if (lang == Lang.ID) Lang.EN else Lang.ID
    val label = if (lang == Lang.ID) "Switch to English" else "Ganti ke Bahasa Indonesia"
    Box(
        Modifier.size(width = 48.dp, height = 44.dp).clip(CircleShape).clickable(role = Role.Button) { onLang(other) }.semantics { contentDescription = label },
        contentAlignment = Alignment.Center,
    ) {
        Text(lang.name, Modifier.clearAndSetSemantics {}.border(2.dp, Juke.Amber, CircleShape).padding(horizontal = 11.dp, vertical = 4.dp), color = Juke.Glow, fontFamily = FontBody, fontWeight = FontWeight.Bold, fontSize = 14.sp)
    }
}

/** A cream paper card for reading text. */
@Composable
fun Paper(modifier: Modifier = Modifier, shape: Shape = RoundedCornerShape(6.dp), content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth().background(Juke.Cream, shape).padding(horizontal = 16.dp, vertical = 13.dp), verticalArrangement = Arrangement.spacedBy(6.dp), content = content)
}
