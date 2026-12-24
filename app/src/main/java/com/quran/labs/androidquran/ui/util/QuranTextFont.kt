package com.quran.labs.androidquran.ui.util

/**
 * The fonts that ayah text can be shown in. Mushaf pages are images, so this only applies where
 * the ayah is drawn as text, like above its translation.
 *
 * @property key the value stored in the preferences (see quran_text_font_values)
 * @property asset the font file, or null for the font that comes with the current page type
 * @property scale evens out how large the fonts look at the same text size
 */
enum class QuranTextFont(val key: String, val asset: String?, val scale: Float) {
  UTHMANIC("uthmanic", null, 1f),
  AMIRI("amiri", "fonts/AmiriQuran.ttf", 0.95f),
  SCHEHERAZADE("scheherazade", "fonts/Scheherazade-Regular.ttf", 1.3f),
  NOTO_NASKH("noto_naskh", "fonts/NotoNaskhArabic-Regular.ttf", 0.95f);

  /**
   * The ayah text is written for the King Fahd Complex font, which gives a few characters another
   * meaning than Unicode does. Other fonts need the standard ones to show the right marks. Every
   * character is replaced by exactly one other, so positions in the text stay the same.
   */
  fun prepareAyahText(text: String): String {
    if (asset == null) return text
    return buildString(text.length) {
      text.forEach { append(STANDARD_CHARACTERS[it] ?: it) }
    }
  }

  companion object {
    private val STANDARD_CHARACTERS = mapOf(
      '\u0657' to '\u08F0', // open fathatan
      '\u065E' to '\u08F1', // open dammatan
      '\u0656' to '\u08F2', // open kasratan
      '\u0652' to '\u06DF', // small circle above a silent letter
      '\u064A' to '\u06CC'  // yeh, which has no dots at the end of a word
    )

    fun fromKey(key: String?): QuranTextFont = entries.firstOrNull { it.key == key } ?: UTHMANIC
  }
}
