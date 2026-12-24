# Tajweed page masks

`app/src/madani/assets/tajweed/<page>.webp` says which tajweed rule each letter of a Madani page
image belongs to. A mask covers the whole page image at 960 pixels wide. The brightness of a pixel
divided by 16 is a `TajweedRule.maskValue`, and 0 is ink without a rule. The app colors the masks and
draws them over the ink of the page, so the letters themselves do not change.

## How they are made

The King Fahd Complex color coded font (V4) draws every word with one layer for each color. Its words
and line breaks are those of the page images, but its letter shapes differ a little. `label.py`
finds the ink of each word using the ayahinfo glyph boxes, pairs its strokes and marks with those of
the font's word, and copies the colors. Where a stroke has several colors, the font's stroke is
warped onto the one in the image first.

```sh
pip install numpy scipy opencv-python-headless pillow fonttools freetype-py
export TAJWEED_WORK=/some/empty/directory
./fetch.sh "$TAJWEED_WORK"
OMP_NUM_THREADS=1 python3 label.py          # about 20 minutes on 4 cores
python3 masks.py ../../app/src/madani/assets/tajweed
```

`label.py` also writes `flags.json`, which scores how badly each word matched. The words with the
highest scores are the ones to look at. `python3 label.py <page>` writes a colored
`preview<page>.png` of a single page instead.

## Limitations

- The rules are those of the font. Nothing here derives tajweed rules from the text.
- The glyph data does not cover sura headers or the basmala above a sura, so they are not colored.
- Where two letters share a stroke, the color changes near the join and not always exactly at it.

## Sources

- Font and word data: King Fahd Glorious Quran Printing Complex, through the quran.com API
- Page images and ayahinfo: android.quran.com
