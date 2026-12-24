package com.quran.labs.androidquran.view

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.LightingColorFilter
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RectF
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.View
import android.widget.ImageView
import androidx.core.graphics.withSave
import androidx.core.graphics.withTranslation
import com.quran.labs.androidquran.ui.tajweed.TajweedMaskLoader
import com.quran.labs.androidquran.ui.tajweed.TajweedRule
import java.util.concurrent.Executors

/** Colors the letters of a page image by tajweed rule and draws the legend in the space below it. */
class TajweedOverlay(private val view: ImageView) {

  private data class Request(val page: Int, val isNightMode: Boolean)

  private var request: Request? = null
  private var colors: Bitmap? = null

  // only the ink of the page takes the color, so the letters keep their exact shapes
  private val colorPaint = Paint(Paint.FILTER_BITMAP_FLAG).apply {
    xfermode = PorterDuffXfermode(PorterDuff.Mode.SRC_ATOP)
  }
  private val dotPaint = Paint(Paint.ANTI_ALIAS_FLAG)
  private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG)
  private val imageBounds = RectF()

  /** Shows the colors of [page], or none if it is null. */
  fun update(page: Int?, isNightMode: Boolean, textBrightness: Int) {
    val brightness = if (isNightMode) textBrightness.coerceIn(0, 255) else 255
    val multiplier = (brightness shl 16) or (brightness shl 8) or brightness
    colorPaint.colorFilter = if (isNightMode) LightingColorFilter(multiplier, 0) else null

    val updated = page?.let { Request(it, isNightMode) }
    if (updated == request) return
    request = updated
    colors = null
    view.invalidate()
    if (updated == null) return

    val assets = view.context.applicationContext.assets
    executor.execute {
      val bitmap = TajweedMaskLoader.load(assets, updated.page, updated.isNightMode)
      mainHandler.post {
        // the view may have moved on to another page or been cleaned up in the meantime
        if (request == updated) {
          colors = bitmap
          view.invalidate()
        }
      }
    }
  }

  fun clear() {
    request = null
    colors = null
  }

  /** Draws the page using [drawPage], with its letters colored. */
  fun drawPage(canvas: Canvas, drawPage: (Canvas) -> Unit) {
    val bitmap = colors
    val drawable = view.drawable
    if (bitmap == null || drawable == null) {
      drawPage(canvas)
      return
    }

    val layer = canvas.saveLayer(0f, 0f, view.width.toFloat(), view.height.toFloat(), null)
    drawPage(canvas)
    canvas.withTranslation(view.paddingLeft.toFloat(), view.paddingTop.toFloat()) {
      concat(view.imageMatrix)
      imageBounds.set(
        0f, 0f, drawable.intrinsicWidth.toFloat(), drawable.intrinsicHeight.toFloat()
      )
      drawBitmap(bitmap, null, imageBounds, colorPaint)
    }
    canvas.restoreToCount(layer)
  }

  /** Draws the legend between the page image and the footer, when there is enough space for it. */
  fun drawLegend(canvas: Canvas, textColor: Int) {
    val isNightMode = request?.isNightMode ?: return
    val drawable = view.drawable
    if (colors == null || drawable == null) return

    imageBounds.set(0f, 0f, drawable.intrinsicWidth.toFloat(), drawable.intrinsicHeight.toFloat())
    view.imageMatrix.mapRect(imageBounds)
    imageBounds.offset(view.paddingLeft.toFloat(), view.paddingTop.toFloat())

    textPaint.color = textColor
    textPaint.textSize = dp(TEXT_SIZE_DP)
    val metrics = textPaint.fontMetrics
    val rowHeight = metrics.descent - metrics.ascent + dp(ROW_SPACING_DP)
    val radius = dp(DOT_RADIUS_DP)
    val dotSpace = 2 * radius + dp(DOT_SPACING_DP)
    val itemSpacing = dp(ITEM_SPACING_DP)

    val labels = TajweedRule.entries.map { view.resources.getString(it.label) }
    val widths = labels.map { dotSpace + textPaint.measureText(it) }
    val availableWidth = (view.width - view.paddingLeft - view.paddingRight).toFloat()
    val rows = legendRows(widths, itemSpacing, availableWidth)

    val top = imageBounds.bottom
    val bottom = (view.height - view.paddingBottom).toFloat()
    val height = rows.size * rowHeight
    if (height > bottom - top) return

    val isRtl = view.resources.configuration.layoutDirection == View.LAYOUT_DIRECTION_RTL
    var baseline = bottom - height - metrics.ascent
    canvas.withSave {
      for (row in rows) {
        val rowWidth = row.sumOf { widths[it].toDouble() }.toFloat() + itemSpacing * (row.size - 1)
        var start = (view.width - rowWidth) / 2f
        for (index in if (isRtl) row.reversed() else row) {
          val width = widths[index]
          dotPaint.color = TajweedRule.entries[index].color(isNightMode)
          val dotX = if (isRtl) start + width - radius else start + radius
          drawCircle(dotX, baseline + (metrics.ascent + metrics.descent) / 2, radius, dotPaint)
          drawText(labels[index], if (isRtl) start else start + dotSpace, baseline, textPaint)
          start += width + itemSpacing
        }
        baseline += rowHeight
      }
    }
  }

  private fun dp(value: Float): Float =
    TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value, view.resources.displayMetrics)

  companion object {
    private const val TEXT_SIZE_DP = 11f
    private const val ROW_SPACING_DP = 3f
    private const val DOT_RADIUS_DP = 4f
    private const val DOT_SPACING_DP = 4f
    private const val ITEM_SPACING_DP = 12f

    private val executor = Executors.newFixedThreadPool(2)
    private val mainHandler = Handler(Looper.getMainLooper())
  }
}

/** Splits items of these widths into rows no wider than [available], as indices. */
internal fun legendRows(
  widths: List<Float>,
  spacing: Float,
  available: Float
): List<List<Int>> {
  val rows = mutableListOf<MutableList<Int>>()
  var used = 0f
  widths.forEachIndexed { index, width ->
    if (rows.isEmpty() || used + spacing + width > available) {
      rows.add(mutableListOf(index))
      used = width
    } else {
      rows.last().add(index)
      used += spacing + width
    }
  }
  return rows
}
