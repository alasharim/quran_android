package com.quran.labs.androidquran.ui.tajweed

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.google.common.truth.Truth.assertThat
import com.quran.labs.androidquran.base.TestApplication
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@Config(application = TestApplication::class, sdk = [33])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@RunWith(RobolectricTestRunner::class)
class TajweedMaskLoaderTest {
  private val assets = ApplicationProvider.getApplicationContext<Context>().assets

  @Test
  fun everyPageHasAMask() {
    val expected = (1..604).map { "$it.webp" }
    assertThat(assets.list("tajweed")!!.toList()).containsExactlyElementsIn(expected)
  }

  @Test
  fun maskValuesAreUniqueAndLeaveZeroForUncoloredInk() {
    val values = TajweedRule.entries.map { it.maskValue }
    assertThat(values).containsNoDuplicates()
    values.forEach { assertThat(it).isIn(1 until TajweedRule.MASK_VALUES) }
    assertThat(TajweedRule.colorTable(false)[0]).isEqualTo(0)
  }

  @Test
  fun pagesOnlyContainColorsFromTheLegend() {
    for (isNightMode in listOf(false, true)) {
      val legend = TajweedRule.entries.map { it.color(isNightMode) }.toSet()
      for (page in listOf(1, 77, 604)) {
        val bitmap = TajweedMaskLoader.load(assets, page, isNightMode)!!
        val pixels = IntArray(bitmap.width * bitmap.height)
        bitmap.getPixels(pixels, 0, bitmap.width, 0, 0, bitmap.width, bitmap.height)

        val found = pixels.toSet() - 0
        assertThat(found).isNotEmpty()
        assertThat(legend).containsAtLeastElementsIn(found)
      }
    }
  }

  @Test
  fun missingPageHasNoColors() {
    assertThat(TajweedMaskLoader.load(assets, 605, false)).isNull()
  }

  @Test
  fun onlyMadaniPagesAreSupported() {
    assertThat(TajweedMaskLoader.supports(null)).isTrue()
    assertThat(TajweedMaskLoader.supports("madani")).isTrue()
    assertThat(TajweedMaskLoader.supports("warsh")).isFalse()
  }
}
