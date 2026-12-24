package com.quran.labs.androidquran.ui.tajweed

import android.content.res.AssetManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.annotation.WorkerThread
import timber.log.Timber
import java.io.IOException

/**
 * Loads the tajweed colors of a page. Each page has a mask in the assets in which the brightness
 * of a pixel, divided by 16, says which [TajweedRule] the ink there belongs to.
 */
object TajweedMaskLoader {

  /** The page types whose images the masks were made for. */
  fun supports(pageType: String?): Boolean = pageType == null || pageType == "madani"

  /** @return the colors for the whole page, transparent where there are none, or null */
  @WorkerThread
  fun load(assets: AssetManager, page: Int, isNightMode: Boolean): Bitmap? {
    return try {
      val options = BitmapFactory.Options().apply {
        inMutable = true
        inScaled = false
        inPreferredConfig = Bitmap.Config.ARGB_8888
      }
      val bitmap = assets.open("tajweed/$page.webp")
        .use { BitmapFactory.decodeStream(it, null, options) } ?: return null
      bitmap.setHasAlpha(true)
      applyColors(bitmap, TajweedRule.colorTable(isNightMode))
      bitmap
    } catch (e: IOException) {
      Timber.w(e, "no tajweed colors for page %d", page)
      null
    } catch (e: OutOfMemoryError) {
      Timber.w(e, "out of memory loading tajweed colors for page %d", page)
      null
    }
  }

  private fun applyColors(bitmap: Bitmap, colors: IntArray) {
    val width = bitmap.width
    val row = IntArray(width)
    for (y in 0 until bitmap.height) {
      bitmap.getPixels(row, 0, width, 0, y, width, 1)
      for (x in 0 until width) {
        row[x] = colors[(row[x] and 0xff) shr 4]
      }
      bitmap.setPixels(row, 0, width, 0, y, width, 1)
    }
  }
}
