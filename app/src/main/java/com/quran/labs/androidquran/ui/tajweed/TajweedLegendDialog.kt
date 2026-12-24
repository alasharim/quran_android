package com.quran.labs.androidquran.ui.tajweed

import android.app.Dialog
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.widget.SwitchCompat
import androidx.core.graphics.drawable.toDrawable
import androidx.fragment.app.DialogFragment
import com.quran.labs.androidquran.R
import com.quran.labs.androidquran.ui.PagerActivity
import com.quran.labs.androidquran.util.QuranSettings

/** Explains the tajweed colors and lets the reader turn them on and off. */
class TajweedLegendDialog : DialogFragment() {

  override fun onCreateDialog(savedInstanceState: Bundle?): Dialog {
    val activity = requireActivity()
    val settings = QuranSettings.getInstance(activity)
    val builder = AlertDialog.Builder(activity, R.style.QuranDialogTheme)
    val inflater = LayoutInflater.from(builder.context)
    val layout = inflater.inflate(R.layout.tajweed_legend_dialog, null)

    val toggle = layout.findViewById<SwitchCompat>(R.id.tajweed_toggle)
    toggle.isChecked = settings.showTajweedColors()
    toggle.setOnCheckedChangeListener { _, isChecked ->
      settings.setShowTajweedColors(isChecked)
      (getActivity() as? PagerActivity)?.refreshQuranPages()
    }

    // match the colors on the page behind the dialog
    val isNightMode = settings.isNightMode
    val rules = layout.findViewById<LinearLayout>(R.id.tajweed_rules)
    for (rule in TajweedRule.entries) {
      val row = inflater.inflate(R.layout.tajweed_legend_row, rules, false)
      row.findViewById<View>(R.id.tajweed_color).background =
        rule.color(isNightMode).toDrawable()
      row.findViewById<TextView>(R.id.tajweed_label).setText(rule.label)
      row.findViewById<TextView>(R.id.tajweed_description).setText(rule.description)
      rules.addView(row)
    }

    return builder
      .setTitle(R.string.menu_tajweed)
      .setView(layout)
      .setPositiveButton(android.R.string.ok, null)
      .create()
  }

  companion object {
    const val TAG = "TajweedLegendDialog"
  }
}
