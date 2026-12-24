package com.quran.labs.androidquran.ui.helpers

import android.content.Context
import android.text.TextPaint
import android.text.style.MetricAffectingSpan
import com.quran.labs.androidquran.ui.util.QuranTextFont
import com.quran.labs.androidquran.ui.util.TypefaceManager

class UthmaniSpan(
  context: Context,
  private val font: QuranTextFont = QuranTextFont.UTHMANIC
) : MetricAffectingSpan() {

  private val typeFace = TypefaceManager.getQuranTextTypeface(context, font)

  override fun updateDrawState(ds: TextPaint) = apply(ds)

  override fun updateMeasureState(paint: TextPaint) = apply(paint)

  private fun apply(paint: TextPaint) {
    paint.typeface = typeFace
    paint.textSize *= font.scale
  }
}
