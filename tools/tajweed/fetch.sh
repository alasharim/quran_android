#!/bin/sh
# Downloads what label.py needs into the directory given as the first argument.
set -e
work=${1:?usage: fetch.sh <work directory>}
mkdir -p "$work/img" "$work/font" "$work/api" "$work/labels"
curl -fsS -o "$work/ayahinfo.zip" https://android.quran.com/data/databases/ayahinfo/ayahinfo_1920.zip
unzip -oq "$work/ayahinfo.zip" -d "$work"
fields=code_v1,code_v2,v2_page,text_uthmani,line_number
for page in $(seq 1 604); do
  name=$(printf '%03d' "$page")
  [ -s "$work/img/$name.png" ] ||
    curl -fsS --retry 4 -o "$work/img/$name.png" "https://android.quran.com/data/width_1920/page$name.png"
  [ -s "$work/font/$page.ttf" ] ||
    curl -fsS --retry 4 -o "$work/font/$page.ttf" "https://verses.quran.foundation/fonts/quran/hafs/v4/colrv1/ttf/p$page.ttf"
  [ -s "$work/api/$page.json" ] ||
    curl -fsS --retry 4 -o "$work/api/$page.json" \
      "https://api.quran.com/api/v4/verses/by_page/$page?words=true&per_page=50&word_fields=$fields"
done
