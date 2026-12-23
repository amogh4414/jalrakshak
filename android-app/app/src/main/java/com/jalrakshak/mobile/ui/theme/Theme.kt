package com.jalrakshak.mobile.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.shape.RoundedCornerShape

private val LightColorScheme = lightColorScheme(
    primary = OceanMid,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD2EBF5),
    onPrimaryContainer = OceanDeep,
    secondary = TealPrimary,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFCDEBE7),
    onSecondaryContainer = Color(0xFF003730),
    tertiary = CyanAccent,
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFD0F2F7),
    onTertiaryContainer = Color(0xFF00363E),
    background = LightBackground,
    onBackground = LightOnSurface,
    surface = LightSurface,
    onSurface = LightOnSurface,
    surfaceVariant = LightSurfaceVariant,
    onSurfaceVariant = LightOnSurfaceVariant,
    outline = LightOutline,
    error = FlagAnomalyCoral,
    onError = Color.White,
    errorContainer = FlagAnomalyCoralBgLight,
    onErrorContainer = Color(0xFF5F140E),
)

private val DarkColorScheme = darkColorScheme(
    primary = CyanSoft,
    onPrimary = OceanDeep,
    primaryContainer = OceanMid,
    onPrimaryContainer = Color(0xFFD6F3FA),
    secondary = Color(0xFF4DB6AC),
    onSecondary = Color(0xFF002B26),
    secondaryContainer = Color(0xFF0E443E),
    onSecondaryContainer = Color(0xFFBDF0EA),
    tertiary = Color(0xFF4DD0E1),
    onTertiary = Color(0xFF002F36),
    tertiaryContainer = Color(0xFF0A4A54),
    onTertiaryContainer = Color(0xFFC8F6FC),
    background = DarkBackground,
    onBackground = DarkOnSurface,
    surface = DarkSurface,
    onSurface = DarkOnSurface,
    surfaceVariant = DarkSurfaceVariant,
    onSurfaceVariant = DarkOnSurfaceVariant,
    outline = DarkOutline,
    error = Color(0xFFF28B82),
    onError = Color(0xFF3E0A07),
    errorContainer = FlagAnomalyCoralBgDark,
    onErrorContainer = Color(0xFFFFD6D2),
)

val JalRakshakShapes = Shapes(
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
    extraLarge = RoundedCornerShape(24.dp),
)

@Composable
fun JalRakshakTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme,
        typography = JalRakshakTypography,
        shapes = JalRakshakShapes,
        content = content,
    )
}
