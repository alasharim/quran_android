package com.quran.labs.androidquran.ui.util

import com.google.common.truth.Truth.assertThat
import org.junit.Test
import java.io.File

class QuranTextFontTest {

  @Test
  fun defaultFontKeepsAyahText() {
    assertThat(QuranTextFont.UTHMANIC.prepareAyahText(ALL_REPLACED)).isEqualTo(ALL_REPLACED)
  }

  @Test
  fun otherFontsGetStandardCharactersAtTheSamePositions() {
    val others = QuranTextFont.entries - QuranTextFont.UTHMANIC
    others.forEach {
      assertThat(it.prepareAyahText("\u0628$ALL_REPLACED\u0628"))
        .isEqualTo("\u0628\u08F0\u08F1\u08F2\u06DF\u06CC\u0628")
    }
  }

  @Test
  fun unknownKeysFallBackToTheDefaultFont() {
    assertThat(QuranTextFont.fromKey(null)).isEqualTo(QuranTextFont.UTHMANIC)
    assertThat(QuranTextFont.fromKey("missing")).isEqualTo(QuranTextFont.UTHMANIC)
    QuranTextFont.entries.forEach { assertThat(QuranTextFont.fromKey(it.key)).isEqualTo(it) }
  }

  @Test
  fun fontFilesExist() {
    QuranTextFont.entries.mapNotNull { it.asset }.forEach {
      assertThat(File("src/madani/assets/$it").exists()).isTrue()
    }
  }

  companion object {
    private const val ALL_REPLACED = "\u0657\u065E\u0656\u0652\u064A"
  }
}
