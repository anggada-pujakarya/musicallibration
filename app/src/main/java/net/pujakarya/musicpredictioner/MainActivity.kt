package net.pujakarya.musicpredictioner

import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.material3.windowsizeclass.ExperimentalMaterial3WindowSizeClassApi
import androidx.compose.material3.windowsizeclass.WindowWidthSizeClass
import androidx.compose.material3.windowsizeclass.calculateWindowSizeClass
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import net.pujakarya.musicpredictioner.ui.AppRoot
import net.pujakarya.musicpredictioner.ui.JukeTheme
import net.pujakarya.musicpredictioner.ui.LocalLang
import net.pujakarya.musicpredictioner.ui.LocalTextScale

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    @OptIn(ExperimentalMaterial3WindowSizeClassApi::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val bars = SystemBarStyle.dark(Color.TRANSPARENT)
        enableEdgeToEdge(statusBarStyle = bars, navigationBarStyle = bars)
        if (savedInstanceState == null) spotifyReturn(intent)
        setContent {
            val windowSize = calculateWindowSizeClass(this)
            val state by vm.state.collectAsStateWithLifecycle()
            JukeTheme {
                CompositionLocalProvider(LocalLang provides state.lang, LocalTextScale provides state.textScale) {
                    AppRoot(vm, state, unfolded = windowSize.widthSizeClass != WindowWidthSizeClass.Compact)
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        spotifyReturn(intent)
    }

    private fun spotifyReturn(intent: Intent?) {
        intent?.data?.takeIf { it.scheme == "musicpredictioner-login" }?.let(vm::spotifyReturn)
    }

    override fun onResume() {
        super.onResume()
        vm.onResume()
    }
}
