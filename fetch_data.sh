#!/usr/bin/env bash
# GAS Webアプリ（site_data.gs）から当日の価格CSVを取得して data/ を更新する。
# 取得に失敗したファイルは前回の内容をそのまま使う（サイトが空になることはない）。
set -u
if [ -z "${SITE_DATA_URL:-}" ]; then echo "SITE_DATA_URL 未設定: 既存の data_*.csvで生成します"; exit 0; fi
ok=0
prev=$(mktemp); cp data_sheet.json "$prev" 2>/dev/null || true
tmp=$(mktemp)
if curl -fsSL --max-time 330 "${SITE_DATA_URL}?action=sitedata" -o "$tmp" && node -e 'const d=JSON.parse(require("fs").readFileSync(process.argv[1],"utf8"));if(!d.tabs||!d.tabs.length)process.exit(1)' "$tmp"; then
  mv "$tmp" data_sheet.json; echo "updated data_sheet.json"; ok=1
else
  echo "WARN: sitedata の取得に失敗。前回の data_sheet.json を使います"; rm -f "$tmp"
fi
for f in __NONE__; do
  tmp=$(mktemp)
  if curl -fsSL --max-time 120 "${SITE_DATA_URL}?action=sitecsv&file=${f}" -o "$tmp" && [ "$(wc -c < "$tmp")" -gt 200 ] && ! grep -qi "<html" "$tmp"; then
    mv "$tmp" "data_${f}.csv"; echo "updated data_${f}.csv ($(wc -l < data_${f}.csv) lines)"; ok=$((ok+1))
  else
    echo "WARN: ${f} の取得に失敗。前回のファイルを使います"; rm -f "$tmp"
  fi
done
node fetch_carddass.js "$prev"; rm -f "$prev"   # 買取表の「カードダス」タブを足す（2026-12-23）
if [ "$ok" -gt 0 ]; then TZ=Asia/Tokyo date +%Y/%m/%d > data_updated.txt; fi
