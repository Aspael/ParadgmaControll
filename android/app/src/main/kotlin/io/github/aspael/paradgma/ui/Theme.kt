package io.github.aspael.paradgma.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.colorResource
import androidx.compose.ui.unit.dp
import io.github.aspael.paradgma.R

val Rounded = RoundedCornerShape(12.dp)

/** As cores ficam em res/values/colors.xml, porque o Android e o Chrome também usam. */
@Composable
fun ParadgmaTheme(content: @Composable () -> Unit) {
    val base = if (isSystemInDarkTheme()) darkColorScheme() else lightColorScheme()
    val surface = colorResource(R.color.surface)
    val text = colorResource(R.color.text)
    MaterialTheme(
        colorScheme = base.copy(
            primary = colorResource(R.color.accent),
            onPrimary = Color.White,
            background = colorResource(R.color.background),
            onBackground = text,
            surface = surface,
            surfaceContainerHigh = surface,
            onSurface = text,
            onSurfaceVariant = colorResource(R.color.muted),
            outline = colorResource(R.color.border),
        ),
        content = content,
    )
}
