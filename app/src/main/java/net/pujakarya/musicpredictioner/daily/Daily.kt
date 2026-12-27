package net.pujakarya.musicpredictioner.daily

import android.Manifest
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.widget.RemoteViews
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import net.pujakarya.musicpredictioner.MainActivity
import net.pujakarya.musicpredictioner.R
import net.pujakarya.musicpredictioner.data.Day
import net.pujakarya.musicpredictioner.data.Http
import net.pujakarya.musicpredictioner.data.Prefs
import net.pujakarya.musicpredictioner.data.Store
import java.time.Duration
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.concurrent.TimeUnit

val WIB: ZoneId = ZoneId.of("Asia/Jakarta")

/** Wakes up just after 09:00 WIB to fetch the new list, refresh the widget and, if switched on, notify. */
object Daily {
    private const val CHANNEL = "daily"

    /** The next 09:01 WIB after `now`. */
    fun next(now: ZonedDateTime): ZonedDateTime {
        val t = now.withZoneSameInstant(WIB).withHour(9).withMinute(1).withSecond(0).withNano(0)
        return if (t.isAfter(now)) t else t.plusDays(1)
    }

    fun schedule(context: Context, at: ZonedDateTime = next(ZonedDateTime.now()), attempt: Int = 0) {
        val pi = PendingIntent.getBroadcast(
            context, 9, Intent(context, DailyReceiver::class.java).putExtra("attempt", attempt),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        context.getSystemService(AlarmManager::class.java).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at.toInstant().toEpochMilli(), pi)
    }

    fun openApp(context: Context): PendingIntent = PendingIntent.getActivity(
        context, 1, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
    )

    suspend fun run(context: Context, attempt: Int) {
        val quick = Http.newBuilder().callTimeout(6, TimeUnit.SECONDS).build()     // a receiver has only a few seconds
        val store = Store(context, quick)
        runCatching { store.refresh() }
        val day = store.current()
        JukeWidget.push(context, day)
        val today = ZonedDateTime.now(WIB).toLocalDate().toString()
        if (day != null && day.date == today) {
            notify(context, day)
            schedule(context)
        } else if (attempt < 4) {
            schedule(context, ZonedDateTime.now().plus(Duration.ofMinutes(20)), attempt + 1)     // GitHub is running late
        } else {
            schedule(context)
        }
    }

    private fun notify(context: Context, day: Day) {
        val prefs = Prefs(context)
        val first = day.hits.firstOrNull() ?: day.undergroundId.firstOrNull() ?: return
        if (!prefs.notify || prefs.notifiedDate == day.date) return
        if (android.os.Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val en = prefs.langEn
        val nm = context.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, if (en) "Daily picks" else "Pilihan harian", NotificationManager.IMPORTANCE_DEFAULT))
        val title = if (!day.ready) {
            if (en) "Warm-up list: ${day.daysSaved} of ${day.daysNeeded} days of data" else "Daftar pemanasan: ${day.daysSaved} dari ${day.daysNeeded} hari data"
        } else if (en) "Today's picks are in" else "Pilihan hari ini sudah ada"
        val text = "${first.code}: ${first.song ?: first.artist}" + if (first.song != null) ", ${first.artist}" else ""
        val n = Notification.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_note).setColor(0xFFA81426.toInt())
            .setContentTitle(title).setContentText(text)
            .setContentIntent(openApp(context)).setAutoCancel(true).build()
        nm.notify(9, n)
        prefs.notifiedDate = day.date
    }
}

private fun BroadcastReceiver.work(block: suspend () -> Unit) {
    val pending = goAsync()
    CoroutineScope(Dispatchers.IO).launch {
        try {
            block()
        } catch (_: Exception) {
            // The next alarm tries again.
        } finally {
            pending.finish()
        }
    }
}

class DailyReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val app = context.applicationContext
        work { Daily.run(app, intent.getIntExtra("attempt", 0)) }
    }
}

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) Daily.schedule(context.applicationContext)
    }
}

class JukeWidget : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        push(context, Store(context).current())
        Daily.schedule(context)
    }

    companion object {
        fun push(context: Context, day: Day?) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, JukeWidget::class.java))
            if (ids.isEmpty()) return
            val en = Prefs(context).langEn
            val p = day?.hits?.firstOrNull() ?: day?.undergroundId?.firstOrNull()
            val v = RemoteViews(context.packageName, R.layout.juke_widget)
            v.setTextViewText(
                R.id.widget_top,
                when {
                    day == null -> "Music Predictioner"
                    !day.ready -> if (en) "Warm-up, ${day.daysSaved}/${day.daysNeeded} days" else "Pemanasan, ${day.daysSaved}/${day.daysNeeded} hari"
                    else -> if (en) "Today's number one" else "Nomor satu hari ini"
                },
            )
            v.setTextViewText(R.id.widget_code, p?.code ?: "A1")
            v.setTextViewText(R.id.widget_song, p?.song ?: p?.artist ?: if (en) "New list at 09.00 WIB" else "Daftar baru pukul 09.00 WIB")
            v.setTextViewText(R.id.widget_artist, if (p?.song != null) p.artist else "")
            v.setOnClickPendingIntent(R.id.widget_root, Daily.openApp(context))
            manager.updateAppWidget(ids, v)
        }
    }
}
