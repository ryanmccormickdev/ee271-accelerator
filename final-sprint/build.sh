#!/bin/bash
# Rebuild the submission files from the editable sources in this folder.
#   ./build.sh          both PDFs and the Part 3 zip
#   ./build.sh p3       Part 3 report PDF only (2-part3-report/part3-report.pdf)
#   ./build.sh p4       Part 4 write-up PDF only (4-part4-report/part4-writeup.pdf)
#   ./build.sh zip      Part 3 code zip only (1-part3-code/assignment3.zip, from 1-part3-code/ee271_part3/)
set -e
cd "$(dirname "$0")"
HERE="$PWD"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
what="${1:-all}"

pdf() {  # pdf <html file> <pdf file>
  "$CHROME" --headless=new --disable-gpu --no-pdf-header-footer --print-to-pdf="$2" "file://$1" 2>/dev/null
  echo "wrote $2 ($(python3 -c 'import re,sys;print(len(re.findall(rb"/Type\s*/Page[^s]",open(sys.argv[1],"rb").read())))' "$2") pages)"
}

if [ "$what" = all ] || [ "$what" = p3 ]; then
  cd "$HERE/2-part3-report"
  pandoc part3-report.md -f gfm -t html5 -s -H style.html --metadata pagetitle="EE271 Part 3 report" -o part3-report.html
  pdf "$PWD/part3-report.html" "$PWD/part3-report.pdf"
fi

if [ "$what" = all ] || [ "$what" = p4 ]; then
  cd "$HERE/4-part4-report"
  pdf "$PWD/part4-writeup.html" "$PWD/part4-writeup.pdf"
fi

if [ "$what" = all ] || [ "$what" = zip ]; then
  cd "$HERE/1-part3-code"
  rm -f assignment3.zip
  zip -qr assignment3.zip ee271_part3 -x '*.DS_Store' '*__pycache__*' '*.swp'
  echo "wrote $PWD/assignment3.zip ($(du -h assignment3.zip | cut -f1), $(unzip -l assignment3.zip | tail -1 | awk '{print $2}') files)"
fi
