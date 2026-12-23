package com.jalrakshak.mobile.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.AnomalyDeviation
import com.jalrakshak.mobile.domain.model.ClusterComparison
import com.jalrakshak.mobile.ui.theme.*
import kotlin.math.abs
import kotlin.math.min

/**
 * Horizontal threshold gauge showing score relative to the model cutoff.
 */
@Composable
fun ThresholdGaugeBar(
    score: Double,
    threshold: Double,
    minValue: Double = 0.0,
    maxValue: Double = 1.0,
    flaggedColor: Color = FlagReviewAmber,
    normalColor: Color = TealPrimary,
    modifier: Modifier = Modifier,
) {
    val span = (maxValue - minValue).coerceAtLeast(0.0001)
    val scoreFrac = ((score - minValue) / span).toFloat().coerceIn(0f, 1f)
    val thresholdFrac = ((threshold - minValue) / span).toFloat().coerceIn(0f, 1f)
    val isFlagged = score >= threshold
    val trackColor = MaterialTheme.colorScheme.surfaceVariant
    val markerColor = MaterialTheme.colorScheme.onSurface

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Canvas(
            modifier = Modifier
                .fillMaxWidth()
                .height(22.dp),
        ) {
            val barTop = 6.dp.toPx()
            val barHeight = 10.dp.toPx()
            val radius = CornerRadius(5.dp.toPx(), 5.dp.toPx())
            drawRoundRect(
                color = trackColor,
                topLeft = Offset(0f, barTop),
                size = Size(size.width, barHeight),
                cornerRadius = radius,
            )
            drawRoundRect(
                color = if (isFlagged) flaggedColor else normalColor,
                topLeft = Offset(0f, barTop),
                size = Size(size.width * scoreFrac, barHeight),
                cornerRadius = radius,
            )
            val tx = size.width * thresholdFrac
            drawLine(
                color = markerColor,
                start = Offset(tx, 1.dp.toPx()),
                end = Offset(tx, size.height - 1.dp.toPx()),
                strokeWidth = 2.5.dp.toPx(),
            )
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = "%.3f".format(minValue),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                text = "Cutoff %.4f".format(threshold),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = "%.3f".format(maxValue),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

/**
 * Member 1 Ridge pH regression visual comparing estimated pH against observed pH on [0, 14].
 */
@Composable
fun PhScaleChart(
    estimate: Double,
    observed: Double?,
    modifier: Modifier = Modifier,
) {
    val trackColor = MaterialTheme.colorScheme.surfaceVariant
    val estimateColor = CyanAccent
    val observedColor = OceanDeep
    val neutralBand = TealPrimary.copy(alpha = 0.2f)

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Canvas(
            modifier = Modifier
                .fillMaxWidth()
                .height(34.dp),
        ) {
            val cy = size.height / 2f
            val h = 10.dp.toPx()
            // Full 0-14 pH axis
            drawRoundRect(
                color = trackColor,
                topLeft = Offset(0f, cy - h / 2f),
                size = Size(size.width, h),
                cornerRadius = CornerRadius(5.dp.toPx(), 5.dp.toPx()),
            )
            // Training IQR reference band (pH 6.09 - 8.09 from artifacts/anomaly.json)
            val q1x = (6.09 / 14.0).toFloat() * size.width
            val q3x = (8.09 / 14.0).toFloat() * size.width
            drawRect(
                color = neutralBand,
                topLeft = Offset(q1x, cy - h / 2f),
                size = Size(q3x - q1x, h),
            )
            val estX = (estimate / 14.0).toFloat().coerceIn(0f, 1f) * size.width
            drawCircle(color = estimateColor, radius = 7.dp.toPx(), center = Offset(estX, cy))
            if (observed != null) {
                val obsX = (observed / 14.0).toFloat().coerceIn(0f, 1f) * size.width
                drawLine(
                    color = observedColor.copy(alpha = 0.55f),
                    start = Offset(estX, cy),
                    end = Offset(obsX, cy),
                    strokeWidth = 3.dp.toPx(),
                )
                drawCircle(color = observedColor, radius = 6.dp.toPx(), center = Offset(obsX, cy))
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text("0 (Acidic)", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("Ref IQR 6.1–8.1", style = MaterialTheme.typography.labelSmall, color = TealPrimary)
            Text("14 (Alkaline)", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

/**
 * Diverging IQR deviation bars for Phase 3 Isolation Forest explanation context.
 */
@Composable
fun IqrDeviationChart(
    deviations: List<AnomalyDeviation>,
    modifier: Modifier = Modifier,
) {
    val maxAbs = (deviations.maxOfOrNull { abs(it.offsetInIqrs) } ?: 1.0).coerceAtLeast(1.5)
    val trackColor = MaterialTheme.colorScheme.surfaceVariant
    val centerLine = MaterialTheme.colorScheme.outline

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        deviations.forEach { item ->
            val frac = (abs(item.offsetInIqrs) / maxAbs).toFloat().coerceIn(0f, 1f)
            val barColor = if (abs(item.offsetInIqrs) >= 1.5) FlagAnomalyCoral else FlagReviewAmber
            Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        text = item.feature,
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Text(
                        text = "%+.2f IQR  (obs %.2f vs med %.2f)".format(
                            item.offsetInIqrs,
                            item.observed,
                            item.trainingMedian,
                        ),
                        style = MaterialTheme.typography.labelSmall,
                        color = barColor,
                    )
                }
                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(10.dp),
                ) {
                    val mid = size.width / 2f
                    drawRoundRect(
                        color = trackColor,
                        size = size,
                        cornerRadius = CornerRadius(5.dp.toPx(), 5.dp.toPx()),
                    )
                    val barW = (size.width / 2f) * frac
                    val left = if (item.offsetInIqrs >= 0) mid else mid - barW
                    drawRoundRect(
                        color = barColor,
                        topLeft = Offset(left, 0f),
                        size = Size(barW, size.height),
                        cornerRadius = CornerRadius(4.dp.toPx(), 4.dp.toPx()),
                    )
                    drawLine(
                        color = centerLine,
                        start = Offset(mid, 0f),
                        end = Offset(mid, size.height),
                        strokeWidth = 1.5.dp.toPx(),
                    )
                }
            }
        }
    }
}

/**
 * Compact horizontal comparison for K-Means cluster salient feature medians vs observed.
 */
@Composable
fun ClusterComparisonBars(
    comparisons: List<ClusterComparison>,
    modifier: Modifier = Modifier,
) {
    val trackColor = MaterialTheme.colorScheme.surfaceVariant
    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        comparisons.forEach { cmp ->
            val maxVal = listOfNotNull(cmp.observed, cmp.median, cmp.referenceMedian).maxOrNull()?.coerceAtLeast(1.0) ?: 1.0
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(cmp.feature, style = MaterialTheme.typography.labelMedium)
                    Text(
                        text = "Obs ${cmp.observed?.let { "%.1f".format(it) } ?: "—"} | Cluster ${"%.1f".format(cmp.median)} | Global ${"%.1f".format(cmp.referenceMedian)}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(14.dp),
                ) {
                    val h = 6.dp.toPx()
                    drawRoundRect(
                        color = trackColor,
                        topLeft = Offset(0f, 4.dp.toPx()),
                        size = Size(size.width, h),
                        cornerRadius = CornerRadius(3.dp.toPx(), 3.dp.toPx()),
                    )
                    val clusterX = min(1f, (cmp.median / maxVal).toFloat()) * size.width
                    drawRoundRect(
                        color = OceanBright.copy(alpha = 0.65f),
                        topLeft = Offset(0f, 4.dp.toPx()),
                        size = Size(clusterX, h),
                        cornerRadius = CornerRadius(3.dp.toPx(), 3.dp.toPx()),
                    )
                    val globalX = min(1f, (cmp.referenceMedian / maxVal).toFloat()) * size.width
                    drawLine(
                        color = Color.Gray,
                        start = Offset(globalX, 1.dp.toPx()),
                        end = Offset(globalX, size.height - 1.dp.toPx()),
                        strokeWidth = 2.dp.toPx(),
                    )
                    cmp.observed?.let { obs ->
                        val obsX = min(1f, (obs / maxVal).toFloat()) * size.width
                        drawCircle(
                            color = TealPrimary,
                            radius = 5.dp.toPx(),
                            center = Offset(obsX, 7.dp.toPx()),
                        )
                    }
                }
            }
        }
    }
}
