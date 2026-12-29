package net.pujakarya.musicpredictioner.ui

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import androidx.core.content.FileProvider
import androidx.core.content.res.ResourcesCompat
import net.pujakarya.musicpredictioner.R
import net.pujakarya.musicpredictioner.data.Lane
import net.pujakarya.musicpredictioner.data.Pick
import java.io.File

/** Draws a 1080 x 1920 story from our own artwork only, so no album cover is ever republished. */
object StoryCard {
    private const val W = 1080
    private const val H = 1920

    private fun font(c: Context, id: Int): Typeface = ResourcesCompat.getFont(c, id) ?: Typeface.DEFAULT_BOLD

    private fun Canvas.block(text: String, face: Typeface, size: Float, color: Int, x: Float, y: Float, width: Int, align: Layout.Alignment = Layout.Alignment.ALIGN_NORMAL, lines: Int = 5): Float {
        var s = size
        fun lay(): StaticLayout {
            val p = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = face; textSize = s; this.color = color }
            return StaticLayout.Builder.obtain(text, 0, text.length, p, width).setAlignment(align).setIncludePad(false).build()
        }
        var l = lay()
        while (l.lineCount > lines && s > 24f) {       // shrink long titles instead of cutting them off
            s *= 0.92f
            l = lay()
        }
        save()
        translate(x, y)
        l.draw(this)
        restore()
        return y + l.height
    }

    fun draw(c: Context, p: Pick, lane: Lane, date: String, ready: Boolean, lang: Lang): Bitmap {
        val en = lang == Lang.EN
        val bmp = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888)
        val g = Canvas(bmp)
        val fill = Paint(Paint.ANTI_ALIAS_FLAG)
        val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND }
        val cherry = Color.parseColor("#A81426")
        val laneColor = when (lane) { Lane.A -> cherry; Lane.B -> Color.parseColor("#8A4300"); Lane.C -> Color.parseColor("#0D5A60"); Lane.D -> Color.parseColor("#5B2A6B") }
        val cream = Color.parseColor("#FFF4DC")
        val amber = Color.parseColor("#FFB42E")
        val walnut = Color.parseColor("#2B1410")
        g.drawColor(walnut)
        fill.color = Color.parseColor("#1F0D0A")
        var x = 0f
        while (x < W) { g.drawRect(x, 0f, x + 4f, H.toFloat(), fill); x += 46f }

        fun arch(inset: Float): Path {
            val r = 440f - inset
            return Path().apply { addRoundRect(RectF(90f + inset, 250f + inset, W - 90f - inset, 1590f - inset), floatArrayOf(r, r, r, r, 40f, 40f, 40f, 40f), Path.Direction.CW) }
        }
        fill.color = Color.parseColor("#170907")
        g.drawPath(arch(0f), fill)
        line.color = Color.argb(70, 255, 163, 26); line.strokeWidth = 58f
        g.drawPath(arch(0f), line)
        line.color = amber; line.strokeWidth = 20f
        g.drawPath(arch(0f), line)
        line.color = Color.parseColor("#C8202F"); line.strokeWidth = 10f
        g.drawPath(arch(34f), line)

        val marquee = font(c, R.font.limelight)
        val typed = font(c, R.font.courier_prime_bold)
        val bold = font(c, R.font.barlow_bold)
        val mid = Layout.Alignment.ALIGN_CENTER
        g.block("Musicallibration", marquee, 74f, Color.parseColor("#FFC65C"), 200f, 440f, W - 400, mid, 1)
        g.block(date, bold, 38f, Color.parseColor("#F3DFBA"), 180f, 520f, W - 360, mid)

        // The record behind the strip.
        fill.color = Color.parseColor("#0C0605")
        g.drawCircle(W / 2f, 760f, 178f, fill)
        line.color = Color.parseColor("#3A2620"); line.strokeWidth = 3f
        for (r in listOf(156f, 134f, 112f, 90f)) g.drawCircle(W / 2f, 760f, r, line)
        fill.color = laneColor
        g.drawCircle(W / 2f, 760f, 66f, fill)
        g.block(p.label, marquee, 56f, cream, W / 2f - 100, 728f, 200, mid, 1)

        // Title strip.
        val left = 170f
        val width = W - 340
        fill.color = cream
        val top = 990f
        g.drawRoundRect(RectF(left, top, left + width, 1500f), 18f, 18f, fill)
        var y = g.block(p.song ?: p.artist, typed, 66f, walnut, left + 40, top + 40, width - 80, lines = 3) + 26
        fill.color = laneColor
        g.drawRect(left, y, left + width, y + 6, fill)
        y = g.block(if (p.song != null) p.artist else genreName(p.genre, lang), bold, 48f, laneColor, left + 40, y + 24, width - 80, lines = 2) + 22
        g.drawRect(left, y, left + width, y + 6, fill)
        y = g.block(p.why?.text(lang) ?: "", bold, 36f, Color.parseColor("#5A3A2C"), left + 40, y + 24, width - 80, lines = 3) + 26

        // The climb, drawn in the space that is left on the strip.
        val low = 1500f - 34f
        if (p.line.size > 1 && low - y > 70f) {
            val n = p.line.size
            val smooth = p.line.indices.map { k -> p.line.subList(maxOf(0, k - 1), minOf(n, k + 2)).average().toFloat() }
            val most = maxOf(smooth.max(), 1f)
            fun px(k: Int) = left + 48 + (width - 96) * k / (n - 1f)
            fun py(v: Float) = low - (low - y) * v / most
            val path = Path().apply { smooth.forEachIndexed { k, v -> if (k == 0) moveTo(px(k), py(v)) else lineTo(px(k), py(v)) } }
            line.color = laneColor
            line.strokeWidth = 9f
            g.drawPath(path, line)
            g.drawCircle(px(n - 1), py(smooth.last()), 15f, fill)
        }

        val note = when {
            lane == Lane.D -> if (en) "My own find" else "Temuanku sendiri"
            !ready -> if (en) "Warm-up list, not a prediction yet" else "Daftar pemanasan, belum prediksi"
            lane == Lane.A -> if (en) "Predicted to climb in Indonesia" else "Diprediksi naik di Indonesia"
            else -> if (en) "Underground, and growing" else "Underground, dan sedang naik"
        }
        g.block(note, bold, 44f, cream, 90f, 1650f, W - 180, mid, 2)
        g.block("Vibe-coded by Snorbro  @angga_80s", bold, 34f, Color.parseColor("#F3DFBA"), 90f, 1740f, W - 180, mid)
        return bmp
    }

    fun share(c: Context, p: Pick, lane: Lane, date: String, ready: Boolean, lang: Lang) {
        val dir = File(c.cacheDir, "story").apply { mkdirs() }
        val file = File(dir, "musicallibration-${p.label}.png")
        file.outputStream().use { draw(c, p, lane, date, ready, lang).compress(Bitmap.CompressFormat.PNG, 100, it) }
        val uri = FileProvider.getUriForFile(c, "${c.packageName}.fileprovider", file)
        val send = Intent(Intent.ACTION_SEND).setType("image/png").putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        send.clipData = android.content.ClipData.newRawUri(null, uri)
        c.startActivity(Intent.createChooser(send, null).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION))
    }
}
