#!/usr/bin/env bash
# Builds the chip course (docs/chip-course/NN-*.md and figures) for reading:
#   build/chip-course/NN-slug.html and .pdf (PDF needs Google Chrome), plus course.html and course.pdf with everything.
#   Each lecture page has links to the earlier and the later lecture at its top and bottom.
# Usage: docs/chip-course/build.sh        all lectures
#        docs/chip-course/build.sh 02     just lecture 02 (and course.html)
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(cd ../.. && pwd)"
command -v pandoc >/dev/null || { echo "pandoc not found (brew install pandoc)" >&2; exit 1; }
only="${1:-}"
out="$REPO/build/chip-course"
mkdir -p "$out"
chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

page() {  # page <output.html> <title> [pandoc flags] <inputs...>
  local o="$1" t="$2"; shift 2
  local args=() tmp
  for a in "$@"; do
    if [ -f "$a" ]; then
      tmp="$out/.src-$(basename "$a")"
      python3 tools/course_pre.py < "$a" > "$tmp"
      args+=("$tmp")
    else args+=("$a"); fi
  done
  pandoc --from gfm --to html5 --standalone --self-contained --resource-path=. \
    --metadata pagetitle="$t" --include-in-header=tools/course-style.html -o "$o" "${args[@]}"
}

lectures=()
for f in [0-9][0-9]-*.md; do [ -f "$f" ] && lectures+=("$f"); done
nav() {  # nav <index into lectures>: writes the earlier / all lectures / later links for that lecture's page
  local i="$1" prev="" next="" f
  if [ "$i" -gt 0 ]; then
    f="${lectures[$((i - 1))]}"
    prev="<a class=\"prev\" href=\"$(basename "$f" .md).html\">&larr; $(sed -n '1s/^# //p' "$f")</a>"
  fi
  if [ "$i" -lt $((${#lectures[@]} - 1)) ]; then
    f="${lectures[$((i + 1))]}"
    next="<a class=\"next\" href=\"$(basename "$f" .md).html\">$(sed -n '1s/^# //p' "$f") &rarr;</a>"
  fi
  echo "<nav class=\"lecnav\">${prev:-<span></span>}<a class=\"all\" href=\"course.html\">All lectures</a>${next:-<span></span>}</nav>"
}

for i in "${!lectures[@]}"; do
  f="${lectures[$i]}"
  name="$(basename "$f" .md)"
  [ -n "$only" ] && [ "${name%%-*}" != "$only" ] && continue
  title="$(sed -n '1s/^# //p' "$f")"
  nav "$i" > "$out/.nav-$name.html"
  page "$out/$name.html" "$title" "--include-before-body=$out/.nav-$name.html" "--include-after-body=$out/.nav-$name.html" "$f"
  if [ -x "$chrome" ]; then
    "$chrome" --headless=new --disable-gpu --no-pdf-header-footer \
      --print-to-pdf="$out/$name.pdf" "file://$out/$name.html" >/dev/null 2>&1 \
      || echo "  (PDF failed for $name; the HTML is fine)" >&2
  fi
  echo "$out/$name.html$([ -f "$out/$name.pdf" ] && echo "  + .pdf")"
done
page "$out/course.html" "EE271 chip course" --toc --toc-depth=1 README.md "${lectures[@]}"
rm -f "$out"/.src-* "$out"/.nav-*
if [ -x "$chrome" ]; then
  "$chrome" --headless=new --disable-gpu --no-pdf-header-footer \
    --print-to-pdf="$out/course.pdf" "file://$out/course.html" >/dev/null 2>&1 \
    || echo "  (PDF failed for the whole course; the HTML is fine)" >&2
fi
echo "$out/course.html (${#lectures[@]} lectures in one page)$([ -f "$out/course.pdf" ] && echo "  + .pdf")"
