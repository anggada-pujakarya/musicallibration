package net.pujakarya.musicpredictioner.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import net.pujakarya.musicpredictioner.R
import net.pujakarya.musicpredictioner.data.Lane

/** The jukebox: dark walnut, glowing amber tubes, cherry red, cream paper strips. */
object Juke {
    val Walnut = Color(0xFF2B1410)
    val Night = Color(0xFF170907)
    val Black = Color(0xFF0C0605)
    val Cream = Color(0xFFFFF4DC)
    val Lit = Color(0xFFFFE3A3)
    val Amber = Color(0xFFFFB42E)
    val Glow = Color(0xFFFFC65C)
    val Soft = Color(0xFFF3DFBA)
    val Cherry = Color(0xFFA81426)
    val CherryTube = Color(0xFFC8202F)
    val PaperSoft = Color(0xFF5A3A2C)
    val KeyEdge = Color(0xFFB79F78)

    fun lane(l: Lane): Color = when (l) {
        Lane.A -> Cherry
        Lane.B -> Color(0xFF8A4300)
        Lane.C -> Color(0xFF0D5A60)
        Lane.D -> Color(0xFF5B2A6B)
    }
}

val FontMarquee = FontFamily(Font(R.font.limelight))
val FontTyped = FontFamily(Font(R.font.courier_prime_bold, FontWeight.Bold))
val FontBody = FontFamily(Font(R.font.barlow_medium, FontWeight.Medium), Font(R.font.barlow_bold, FontWeight.Bold))

/** The person's text size for the strips, on top of the phone's own font size. */
val LocalTextScale = staticCompositionLocalOf { 1f }

@Composable
fun strip(size: Float): TextUnit = (size * LocalTextScale.current).sp

@Composable
fun JukeTheme(content: @Composable () -> Unit) {
    val colors = darkColorScheme(
        primary = Juke.Amber, onPrimary = Juke.Walnut, secondary = Juke.CherryTube, onSecondary = Juke.Cream,
        background = Juke.Walnut, onBackground = Juke.Cream, surface = Juke.Night, onSurface = Juke.Cream,
        surfaceVariant = Juke.Walnut, onSurfaceVariant = Juke.Soft, outline = Juke.KeyEdge,
        surfaceContainerHigh = Juke.Walnut, surfaceContainerHighest = Juke.Walnut,
    )
    val base = MaterialTheme.typography
    fun TextStyle.body() = copy(fontFamily = FontBody)
    MaterialTheme(
        colorScheme = colors,
        typography = base.copy(
            bodyLarge = base.bodyLarge.body(), bodyMedium = base.bodyMedium.body(), bodySmall = base.bodySmall.body(),
            titleLarge = base.titleLarge.body(), titleMedium = base.titleMedium.body(), labelLarge = base.labelLarge.body(), headlineSmall = base.headlineSmall.body(),
        ),
        content = content,
    )
}

/** Quiet vertical wood grain. */
fun Modifier.woodGrain(): Modifier = drawBehind {
    drawRect(Juke.Walnut)
    val step = 23.dp.toPx()
    var x = 0f
    while (x < size.width) {
        drawRect(Color(0x24000000), Offset(x, 0f), Size(2.dp.toPx(), size.height))
        drawRect(Color(0x08FFFFFF), Offset(x + 9.dp.toPx(), 0f), Size(1.dp.toPx(), size.height))
        x += step
    }
}
