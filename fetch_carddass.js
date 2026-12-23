#!/usr/bin/env node
/* 買取表の「カードダス」タブを、公開CSV（リンクを知っている全員が閲覧可）から直接読んで data_sheet.json に足す（2026-12-23 本人指示）。
   GASのウェブアプリが「サイト掲載タブ」に対応した版に切り替わると、カードダスは data_sheet.json に最初から入るので、そのときは何もしない。
   ・「サイト掲載タブ」に カードダス の行が無いときは載せない（買取表側で出す・出さないを決められる）
   ・取得に失敗したとき・中身がおかしいときは、前回の data_sheet.json のカードダスをそのまま使う */
const fs = require("fs"), path = require("path");
const { parseCSV } = require("./lib.js");
const FILE = path.join(__dirname, "data_sheet.json"), TAB = "カードダス", CAT = "カードダス";
const SHEET = "1gtUjjGDQvFAE2PR_QDe343wFHS48PbqcHuuLTmT-4YQ";
const num = s => Number(String(s || "").replace(/[^\d]/g, "")) || 0;
/** CSV（A種類 B カード名 C パック型番 D レアリティ E 型番 F ラッシュ買取 G 買取価格 H 画像URL I 備考）→ 行。形が違えば null */
function toRows(csv) {
  const v = parseCSV(String(csv).replace(/^\uFEFF/, "")), h = (v[0] || []).map(x => String(x).trim());
  if (h[0] !== "種類" || h[1] !== "カード名" || h[7] !== "画像URL") return null;   // 数字の列（F・G）の見出しはCSVでは空になるので見ない
  const g = x => String(x || "").trim().replace(/^[-ー－]$/, "");
  return v.slice(1).map(r => ({ pack: g(r[0]), name: g(r[1]), exp: g(r[2]), rarity: g(r[3]), no: g(r[4]), price: num(r[6]), price2: 0, img: g(r[7]), note: g(r[8]), oonly: 0, up5: 0 })).filter(r => r.name && r.price > 0);
}
const listed = csv => parseCSV(String(csv).replace(/^\uFEFF/, "")).some(r => String(r[0] || "").trim() === TAB && String(r[1] || "").trim() === CAT);
async function get(tab) {
  const r = await fetch(`https://docs.google.com/spreadsheets/d/${SHEET}/gviz/tq?tqx=out:csv&headers=0&sheet=${encodeURIComponent(tab)}`, { signal: AbortSignal.timeout(60000) });
  const t = await r.text(); if (!r.ok || /^\s*</.test(t)) throw new Error(`${tab}: HTTP ${r.status}`);
  return t;
}
async function main() {
  const data = JSON.parse(fs.readFileSync(FILE, "utf8"));
  if (data.tabs.some(t => t.cat === CAT && !t.viaCsv)) { console.log("カードダス: GASのデータに入っているのでそのまま使います"); return; }
  const prevFile = process.argv[2], prev = prevFile && fs.existsSync(prevFile) ? (JSON.parse(fs.readFileSync(prevFile, "utf8")).tabs || []).find(t => t.cat === CAT) : data.tabs.find(t => t.cat === CAT);
  let tab = prev || null;
  try {
    if (!listed(await get("サイト掲載タブ"))) { tab = null; console.log("カードダス: 「サイト掲載タブ」に無いので載せません"); }
    else {
      const rows = toRows(await get(TAB));
      if (!rows || rows.length < 50) throw new Error(`中身がおかしいので使いません（${rows ? rows.length + "行" : "見出し違い"}）`);
      tab = { tab: TAB, cat: CAT, viaCsv: 1, rows }; console.log(`カードダス: ${rows.length} 件`);
    }
  } catch (e) { console.log("WARN: カードダスの取得に失敗。前回の内容を使います: " + (e && e.message || e)); }
  data.tabs = data.tabs.filter(t => t.cat !== CAT);
  if (tab) { const i = data.tabs.findIndex(t => t.cat === "汎用"); data.tabs.splice(i < 0 ? data.tabs.length : i, 0, tab); }
  fs.writeFileSync(FILE, JSON.stringify(data));
}
module.exports = { toRows, listed };
if (require.main === module) main().catch(e => { console.error("WARN: カードダス:", e); process.exit(0); });   // ここの失敗でサイトの公開は止めない
