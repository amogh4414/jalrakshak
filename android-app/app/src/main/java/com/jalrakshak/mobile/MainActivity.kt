package com.jalrakshak.mobile

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.jalrakshak.mobile.ui.navigation.JalRakshakApp
import com.jalrakshak.mobile.ui.theme.JalRakshakTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val container = (application as JalRakshakApplication).container
        setContent {
            JalRakshakTheme {
                JalRakshakApp(container = container)
            }
        }
    }
}
