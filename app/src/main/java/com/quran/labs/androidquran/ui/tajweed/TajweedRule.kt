package com.quran.labs.androidquran.ui.tajweed

import androidx.annotation.ColorInt
import androidx.annotation.StringRes
import com.quran.labs.androidquran.R

/**
 * The tajweed rules that are colored on the page, in the order the legend lists them.
 *
 * @property maskValue the value marking this rule in the page masks under assets/tajweed (see
 * tools/tajweed). The masks and colors follow the King Fahd Complex color coded mushaf.
 */
enum class TajweedRule(
  val maskValue: Int,
  @param:ColorInt val color: Int,
  @param:ColorInt val nightColor: Int,
  @param:StringRes val label: Int,
  @param:StringRes val description: Int
) {
  MADD_NECESSARY(
    3, 0xffb50000.toInt(), 0xffe30000.toInt(),
    R.string.tajweed_madd_necessary, R.string.tajweed_madd_necessary_description
  ),
  MADD_OBLIGATORY(
    9, 0xfff40000.toInt(), 0xffff5e8e.toInt(),
    R.string.tajweed_madd_obligatory, R.string.tajweed_madd_obligatory_description
  ),
  MADD_PERMISSIBLE(
    4, 0xffff7b00.toInt(), 0xffff8e3b.toInt(),
    R.string.tajweed_madd_permissible, R.string.tajweed_madd_permissible_description
  ),
  MADD_NORMAL(
    5, 0xffce9e00.toInt(), 0xffffc1e0.toInt(),
    R.string.tajweed_madd_normal, R.string.tajweed_madd_normal_description
  ),
  GHUNNAH(
    6, 0xff09b000.toInt(), 0xff26b55d.toInt(),
    R.string.tajweed_ghunnah, R.string.tajweed_ghunnah_description
  ),
  QALQALAH(
    8, 0xff2fadff.toInt(), 0xff00deff.toInt(),
    R.string.tajweed_qalqalah, R.string.tajweed_qalqalah_description
  ),
  TAFKHEEM(
    7, 0xff3f48e6.toInt(), 0xff3c84d5.toInt(),
    R.string.tajweed_tafkheem, R.string.tajweed_tafkheem_description
  ),
  SILENT(
    1, 0xffa5a5a5.toInt(), 0xff9d9999.toInt(),
    R.string.tajweed_silent, R.string.tajweed_silent_description
  );

  @ColorInt
  fun color(isNightMode: Boolean): Int = if (isNightMode) nightColor else color

  companion object {
    /** Colors indexed by mask value; values without a rule are transparent. */
    fun colorTable(isNightMode: Boolean): IntArray {
      val table = IntArray(MASK_VALUES)
      entries.forEach { table[it.maskValue] = it.color(isNightMode) }
      return table
    }

    const val MASK_VALUES = 16
  }
}
