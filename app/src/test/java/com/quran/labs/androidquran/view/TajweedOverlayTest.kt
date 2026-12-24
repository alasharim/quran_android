package com.quran.labs.androidquran.view

import com.google.common.truth.Truth.assertThat
import org.junit.Test

class TajweedOverlayTest {

  @Test
  fun legendFillsEachRowBeforeStartingTheNext() {
    val rows = legendRows(listOf(40f, 40f, 40f, 90f), 10f, 100f)
    assertThat(rows).containsExactly(listOf(0, 1), listOf(2), listOf(3)).inOrder()
  }

  @Test
  fun legendItemWiderThanTheScreenGetsItsOwnRow() {
    val rows = legendRows(listOf(20f, 150f, 20f), 10f, 100f)
    assertThat(rows).containsExactly(listOf(0), listOf(1), listOf(2)).inOrder()
  }
}
