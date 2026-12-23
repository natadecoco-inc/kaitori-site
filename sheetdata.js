// 買取表スプレッドシート（GAS sitedata JSON）→ 商品データ、Myca画像カタログ（master_images.csv）での画像引き当て
const { parseCSV, norm, hashId, CARD_PREFIX, THUMB_PREFIX } = require("./lib.js");

const strip = s => (s || "").replace(/＆/g, "&").replace(/[\s　・･\-－—「」]/g, "").toLowerCase();
const stripBox = s => strip(s).replace(/box/g, "").replace(/ボックス/g, "").replace(/[（）()［］\[\]]/g, "");
const baseName = s => strip(s.replace(/[（(].*?[)）]/g, "").replace(/LV\.?\s*\d+/gi, ""));
const hints = s => [...(s.match(/[（(](.*?)[)）]/g) || []).flatMap(h => h.slice(1, -1).replace(/※/g, "").split(/[\/／・]/)).map(strip), ...s.replace(/[（(].*?[)）]/g, "").split(/[\s　]+/).slice(1).map(strip)].filter(Boolean);
const dedupeKey = r => norm(r.name).replace(/[（）()［］\[\]「」【】、,.．。!！?？]/g, "") + "|" + norm(r.no) + "|" + norm(r.exp);

/* カード名の照合キー：括弧・LV・記号・空白を除き、ex/EX/ＥＸ や δ 表記のゆれをそろえる */
const nameKey = s => (s || "").normalize("NFKC").replace(/[（(].*?[)）]/g, "").replace(/LV\.?\s*\d+/gi, "")
  .replace(/δ-?デルタ種?/g, "δ").replace(/[\s・･\-—「」【】\[\]☆★♪!?,.\/_&＆']/g, "").toLowerCase();
// 名前の照合（型番が一致している候補どうしで使う）：同じ名前か、片方がもう片方を含むとき
const nameOK = (sheet, catalog) => { const a = nameKey(sheet), b = nameKey(catalog); if (!a || !b) return false; return a === b || (a.length >= 2 && (b.includes(a) || a.includes(b))); };
/** master_images.csv を読み込んで索引を作る */
function loadCatalog(csvText) {
  const rows = parseCSV(csvText.replace(/^﻿/, ""));
  const head = rows[0]; const ix = Object.fromEntries(head.map((h, i) => [h, i]));
  const all = rows.slice(1).filter(r => r.length >= head.length).map(r => ({
    id: r[ix.id], name: r[ix.display_name], exp: r[ix.expansion], no: r[ix.cardnumber], rarity: r[ix.rarity], pack: r[ix.pack_name],
    old: r[ix.keyword] === "旧裏", category: r[ix.category_display_name], img: THUMB_PREFIX + r[ix.image_url]
  }));
  const cards = all.filter(x => x.category === "カード");
  const byExpNo = new Map(), byExpNoList = new Map(), byNoAll = new Map(), byNoList = new Map();
  for (const c of cards) {
    if (!c.no) continue;
    const k = (c.exp + "|" + c.no).toLowerCase();
    if (!byExpNo.has(k)) byExpNo.set(k, c.img);
    if (!byExpNoList.has(k)) byExpNoList.set(k, []); byExpNoList.get(k).push(c);
    if (!byNoAll.has(c.no)) byNoAll.set(c.no, new Set()); byNoAll.get(c.no).add(c.img);
    if (!byNoList.has(c.no)) byNoList.set(c.no, []); byNoList.get(c.no).push(c);
  }
  const byNo = new Map([...byNoAll].filter(([, s]) => s.size === 1).map(([k, s]) => [k, [...s][0]]));
  const boxes = all.filter(x => x.category === "ボックス").map(x => ({ ...x, key: stripBox(x.name) }));
  const old = cards.filter(x => x.old).map(x => ({ ...x, key: strip(x.name), base: baseName(x.name) }));
  return { byExpNo, byExpNoList, byNo, byNoList, boxes, old, cardsByName: groupBy(cards, c => strip(c.name)), byNameKey: groupBy(cards, c => nameKey(c.name)) };
}
function groupBy(arr, f) { const m = new Map(); for (const x of arr) { const k = f(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); } return m; }

const CAT_SLUG = { "ポケモン": "pk", PSA: "psa", BOX: "box", "旧裏": "old", "旧弾": "kyu", "カードダス": "cd", "汎用": "misc" };
/** GAS の sitedata JSON → 商品配列（タブの順で重複を除く） */
function sheetToItems(data, cfg) {
  const seen = new Set(), out = [];
  for (const t of data.tabs || []) {
    for (const r of t.rows || []) {
      const key = t.cat + "|" + dedupeKey(r);
      if (seen.has(key)) continue; seen.add(key);
      const exp = (r.exp || "").replace(/^(その他|-)$/, ""), no = r.no || "";
      const code = no ? (/[A-Za-z]/.test(no) ? no : [exp, no].filter(Boolean).join(" ")) : "";
      out.push({
        id: `${CAT_SLUG[t.cat] || "c"}-${hashId(t.cat + "|" + norm(r.name) + "|" + norm(no) + "|" + norm(exp))}`,   // URLに使うので英数字だけ
        name: r.name, code, set: r.pack || "", rarity: r.rarity || "-", grade: t.cat === "PSA" ? "PSA10" : "素体",
        type: t.cat === "BOX" ? "ボックス" : "シングル", cat: t.cat, no, exp, price: r.price, price2: r.price2 || 0,
        img: r.img || "", note: r.note || "", kw: "", order: 0, tab: t.tab, up5: r.up5 ? 1 : 0
      });
    }
  }
  return out;
}

/** 画像の引き当て */
/** image_overrides.csv（カテゴリ,名前,画像パス）— 自動引き当てが違うときに手で指定する */
function loadOverrides(csvText) {
  const m = new Map();
  if (!csvText) return m;
  // 4列目（型番）があるときは「カテゴリ＋名前＋型番」で指定する（同じ名前で型番違いの行があるため）
  for (const r of parseCSV(csvText.replace(/^﻿/, "")).slice(1)) { if (r.length >= 3 && r[1]) m.set(r[0] + "|" + norm(r[1]) + (r[3] && r[3].trim() ? "|" + norm(r[3]) : ""), r[2].trim()); }
  return m;
}
function resolveImages(items, cat, overrides = new Map()) {
  for (const it of items) {
    const ov = overrides.get(it.cat + "|" + norm(it.name) + "|" + norm(it.no || "")) || overrides.get(it.cat + "|" + norm(it.name));
    if (ov) { it.img = ov === "-" ? "" : /^https?:/.test(ov) ? ov : THUMB_PREFIX + ov; it.imgCands = 1; continue; }
    if (it.img) continue;
    if (it.cat === "汎用") continue;
    if (it.cat === "BOX") { it.img = matchBox(it, cat); continue; }
    if (it.cat === "旧裏") { it.img = matchOld(it, cat) || matchCard(it, cat) || ""; continue; }
    if (it.cat === "旧弾") { it.img = matchCard(it, cat) || ""; continue; }   // eカード・ADV/PCG/DP等は型番＋名前＋パック名で照合
    it.img = matchCard(it, cat) || "";
  }
}
function scoreCands(it, cands, cat) {
  const expAlnum = it.exp.replace(/[^A-Za-z0-9+\-]/g, "").toLowerCase(), color = { 青: "B", 赤: "R", 緑: "G", 白: "W", 黒: "K", 黄: "Y", 銀: "S", 金: "G" }[(it.exp.match(/[青赤緑白黒黄銀金]/) || [])[0]];
  const hs = hints(it.name);
  return cands.map(x => {
      let sc = 0; const xe = (x.exp || "").toLowerCase();
      if (it.exp && xe === it.exp.toLowerCase()) sc += 4; else if (expAlnum && xe === expAlnum) sc += 3; else if (!it.exp && !xe) sc += 1;
      if (color && new RegExp("_" + color + "[_/]").test(x.img)) sc += 1;
      if (strip(x.name) === strip(it.name)) sc += 1;
      if (hs.length && hs.some(h => strip(x.name).includes(h) || strip(x.pack).includes(h))) sc += 1;
      // ミラー・マスターボールミラー等：括弧内の指定とカタログのレアリティ欄を突合（指定なしなら通常版を優先）
      const xr = strip(x.rarity || ""), wantMirror = hs.some(h => /ミラー/.test(h));
      if (hs.some(h => h && xr === h)) sc += 3;
      if (wantMirror && /ミラー/.test(xr)) sc += 2;
      if (!wantMirror && /ミラー/.test(xr)) sc -= 2;
      if (it.rarity && it.rarity !== "-" && x.rarity === it.rarity) sc += 1;
      if (it.set) { const sp = strip(it.set).replace(/[（）()]/g, ""), xp = strip(x.pack); if (sp && xp && (xp.includes(sp) || sp.includes(xp))) sc += 2; }   // シートのパック名（A列）とカタログのパック名
      return { x, sc };
    }).sort((a, b) => b.sc - a.sc);
}
/* 番号のある通常カード：同じ型番の候補の中から「名前が一致するもの」だけを採用し、パック型番・色（版）で絞る。
   名前が合う候補が無いときは画像なし（違うカードを出すより安全）。カタログにその弾が無いときだけ命名規則から推定する */
function matchCard(it, cat) {
  it.imgWhy = "";
  // 「XY-P」「SM-P」のように番号のない型番は、型番としては使わない（同じ型番のカードが何十枚もあるため）
  const specificNo = /\d/.test(it.no || "");   // 数字を含むものだけを型番として扱う
  if (it.no && specificNo) {
    if (/[+＋~〜]|\s\d/.test(it.no)) { const first = { ...it, no: it.no.split(/[+＋~〜\s]+/)[0].trim() }; const r = matchCard(first, cat); if (r) { it.imgAlt = first.imgAlt; it.imgWhy = first.imgWhy; return r; } }
    const all = cat.byNoList.get(it.no) || [];
    const expAlnum = it.exp.replace(/[^A-Za-z0-9+\-]/g, "").toLowerCase(), color = { 青: "B", 赤: "R", 緑: "G", 白: "W", 黒: "K", 黄: "Y", 銀: "S", 金: "G" }[(it.exp.match(/[青赤緑白黒黄銀金]/) || [])[0]];
    const hs = hints(it.name);
    const scored = scoreCands(it, all.filter(x => nameOK(it.name, x.name)), cat);
    if (scored.length) {
      it.imgCands = scored.filter(z => z.sc === scored[0].sc).length; it.imgWhy = "no+name";
      return scored[0].x.img;
    }
    if (all.length) { it.imgWhy = "no-only(名前不一致)"; }   // 同じ型番はあるが名前が合わない → 画像なし
    // 命名規則からの推定：カタログにその弾（パック型番）のカードが1枚も無いときだけ
    const knownExp = expAlnum && [...cat.byExpNoList.keys()].some(k => k.startsWith(expAlnum + "|"));
    let m, c = [];
    if (!all.length && (m = it.no.match(/^(\d+)\/([A-Za-z]+-P)$/))) c = [`${m[2]}/${m[2]}_${m[1]}.jpg`, `${m[2]}/${m[2].toLowerCase()}${m[1]}.jpg`];
    else if (!all.length && !knownExp && /^[A-Za-z0-9+]+$/.test(it.exp) && (m = it.no.match(/^(\d+)\/\d+$/))) {
      const e = it.exp.replace("+", "p"), E2 = e.slice(0, 2).toUpperCase() + e.slice(2);
      c = [...new Set([`${e}/${e}_${m[1]}.jpg`, `${e}/${e.toUpperCase()}_${m[1]}.jpg`, `${e.toLowerCase()}/${e}_${m[1]}.jpg`, `${e.toLowerCase()}/${e.toLowerCase()}_${m[1]}.jpg`, `${E2}/${E2}_${m[1]}.jpg`])];
    }
    if (c.length) { it.imgAlt = c.slice(1).map(x => CARD_PREFIX + x); it.imgWhy = "guess"; return CARD_PREFIX + c[0]; }
    // 型番があるのにカタログでその型番が見つからないカードは、名前だけでは決めない（新弾でRRの画像がSAR/MURに付くのを防ぐ）
    return "";
  }
  // 型番なし：名前だけで決めると別のカードに当たるので、次のどちらかのときだけ画像を付ける
  //  ・同じ名前のカードがカタログに1枚しかなく、シート名に括弧書き（バージョン違いの指定）がない
  //  ・シートのパック名とカタログのパック名が一致していて、その中で1枚に決まる
  const hs0 = hints(it.name).filter(h => h.length >= 2 && !/^(キラ|ミラー|未開封|開封済|プロモ|ジャンボカード|日本語|英語版)$/.test(h));
  const base = nameKey(it.name);
  let same = cat.byNameKey.get(base) || [];
  // 「チャンピオンズフェスティバル(2019)」→ カタログ「チャンピオンズフェスティバル 2019」のように、括弧の中身が名前の一部になっている場合
  for (const h of hs0) { const k = cat.byNameKey.get(base + nameKey(h)); if (k && k.length) same = same.concat(k.map(x => ({ ...x, viaHint: true }))); }
  if (!same.length) return "";
  const hasHint = /[（(]/.test(it.name);
  const imgs = l => [...new Set(l.map(x => x.img))];
  if (!hasHint && imgs(same).length === 1) { it.imgCands = 1; it.imgWhy = "name-only(1枚だけ)"; return same[0].img; }
  const sp = strip(it.set || "");
  if (!hasHint && sp.length >= 3) { const inPack = same.filter(x => { const xp = strip(x.pack || ""); return xp && (xp === sp || xp.includes(sp) || sp.includes(xp)); });
    if (imgs(inPack).length === 1) { it.imgCands = 1; it.imgWhy = "name+pack"; return inPack[0].img; } }
  if (hasHint && hs0.length) {   // 括弧書きの語がカタログの名前かパック名に入っている候補が、1枚に決まるときだけ
    const hit = same.filter(x => x.viaHint || hs0.some(h => strip(x.name).includes(h) || strip(x.pack || "").includes(h)));
    if (imgs(hit).length === 1) { it.imgCands = 1; it.imgWhy = "name+hint"; return hit[0].img; } }
  return "";
}
/* BOX・パック・デッキ：シートの名前（「拡張パック第5弾「リューズブラスト」」「海からの風【未開封パック】」など）から
   飾りの語を取りのぞいた「芯の名前」で、Mycaカタログ（「リューズブラスト BOX」「リューズブラスト」）に当てる。
   シートの種類（パック列）がBOX系ならカタログ名に BOX が付く方を、パック系なら付かない方を優先する。 */
const boxCore = s => (s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").normalize("NFKC").replace(/【.*?】/g, "").replace(/ポケモンカードゲーム/g, "")
  .replace(/(強化)?拡張パック|ハイクラスパック|コンセプトパック|強化パック|映画公開記念|第\s*\d+\s*弾|シリーズ/g, "")
  .replace(/box|ボックス/gi, "").replace(/[\s　・･\-－—「」『』（）()\[\]［］&＆+＋\/／:：!！,、.。]/g, "").toLowerCase();
function matchBox(it, cat) {
  const k = stripBox(it.name); if (!k) return "";
  if (!cat.boxes[0] || cat.boxes[0].core === undefined) for (const b of cat.boxes) { b.core = boxCore(b.name); b.isBox = /box|ボックス/i.test(b.name); }
  const tag = (it.name.match(/【(.*?)】/) || [])[1] || "", kind = it.set || "";
  const wantBox = !/パック|デッキ|セット/.test(tag) && /^(BOX|スペシャルBOX|MEGA|SV|SS|SM|XY|BW)$/i.test(kind) || (!tag && !kind);
  const pick = c => { if (!c.length) return ""; const p = c.filter(b => b.isBox === wantBox); return (p.length ? p : c)[0].img; };
  const ex = cat.boxes.filter(b => b.key === k); if (ex.length) return pick(ex);
  const core = boxCore(it.name); if (core.length < 2) return "";
  const same = cat.boxes.filter(b => b.core === core && (wantBox || !b.isBox)); if (same.length) return pick(same);
  if (core.length < 4) return "";
  // 違う商品の画像を出さないため、ゆるい部分一致は使わない。次の2つだけ認める：
  //  (a) シート名の括弧書き（(カード付き) など）を除くとカタログ名と同じ
  //  (b) カタログ名が「決まった前後の語（トイザらス限定・スペシャルBOX・構築済みデッキ・ex・GX など）＋シート名」になっている
  const core2 = boxCore(it.name.replace(/[（(].*?[)）]/g, ""));
  // (a) 括弧書きを除いて同じ、という当て方は別商品に当たるおそれがあるので使わない（確認済みのものだけ image_overrides.csv で指定する）
  const AFFIX = /^(トイザらス限定|スペシャル|構築済みデッキ|ポケモンジム|ex|gx)*$/;
  const sameB = cat.boxes.filter(b => b.core !== core && b.core.includes(core) && AFFIX.test(b.core.replace(core, "")));
  // パック単品に BOX の画像は当てない（その逆は、BOXしか載っていないセット商品があるので認める）
  if (sameB.length) return pick(wantBox ? sameB : sameB.filter(b => !b.isBox));
  // (c) 名前の後ろだけ一致、という当て方も使わない（同上）
  return "";
}
/* 旧裏：シートの「名前 LV.xx(ヒント/ヒント)」を Myca の 旧裏カード（名前（補足）, パック名）に当てる。
   候補＝括弧を除いた名前が同じもの。括弧内のヒント（/ ・ で区切り）がパック名か補足に含まれるほど高得点。
   シートにないのに補足が付いている候補（マークなし等）は減点。同点ならカタログ順の先頭。 */
const OLD_HINT_ALIAS = { 初版: ["初版"], マークなし: ["マークなし"], マークあり: ["第1弾拡張パック"], 拡張シート: ["拡張シート"], クイックスターター: ["クイックスターター"],
  イントロパック: ["イントロパック"], サザンアイランド: ["サザンアイランド"], ジムマーク問わず: ["ポケモンジム"], 通信交換: ["通信進化"], トレーナーズ: ["トレーナーズ"],
  ファンクラブ: ["ファンクラブ"], とりかえっこ: ["とりかえっこ"], GB: ["ポケモンカードGB"], コロコロ付録: ["コロコロ"], 未開封: [], 英語表記: [], 光沢なし: [] };
const oldHints = s => [...(s.match(/[（(](.*?)[)）]/g) || [])].flatMap(h => h.slice(1, -1).split(/[\/／・,、]/)).map(x => x.trim()).filter(Boolean);
function matchOld(it, cat) {
  const b = baseName(it.name); if (!b) return "";
  let c = cat.old.filter(x => x.base === b); if (!c.length) c = cat.old.filter(x => x.key.includes(b));
  if (!c.length) return "";
  // LVが両方に書いてあって違うものは、別のカードなので候補から外す
  const lvOf = t => { const m = (t || "").normalize("NFKC").match(/LV\.?\s*(\d+)/i); return m ? m[1] : ""; };
  const myLv = lvOf(it.name);
  if (myLv) c = c.filter(x => { const l = lvOf(x.name); return !l || l === myLv; });
  if (!c.length) return "";
  const rr = it.rarity;
  if (rr && rr !== "-" && rr !== "P") { const f = c.filter(x => x.rarity === rr); if (f.length) c = f; }
  if (rr === "P") { const f = c.filter(x => /PROMO/i.test(x.rarity)); if (f.length) c = f; }
  const hs = oldHints(it.name);
  const wantsNoMark = hs.includes("マークなし");
  const scored = c.map(x => {
    const hay = strip(x.pack) + "|" + strip(x.name);
    let s = 0;
    for (const h of hs) {
      const keys = OLD_HINT_ALIAS[h] || [h];
      if (keys.some(k => hay.includes(strip(k)))) s += 2;
      else if (strip(h).length >= 4 && hay.includes(strip(h).slice(0, 4))) s += 1;   // 「チャンピオンロード2000金箔押し」→パック名「チャンピオンロード2000 来場記念」など前方一致
    }
    if (hs.includes("マークあり") && /初版/.test(x.pack)) s -= 3;
    if (!wantsNoMark && /マークなし/.test(x.name)) s -= 3;
    if (hs.includes("プレミアムファイル") && x.pack.trim() === "プレミアムファイル") s += 1;
    if (!hs.length && /拡張パック|ジム拡張|ポケモンジム/.test(x.pack)) s += 1;   // ヒント無しなら通常パック優先
    return { x, s };
  }).sort((a, b) => b.s - a.s);
  const tied = scored.filter(z => z.s === scored[0].s); it.imgCands = tied.length; it.imgCandList = tied.map(z => ({ img: z.x.img, pack: z.x.pack, name: z.x.name }));
  // 同点の候補が複数あって画像が違うときは、どれか決められないので画像なしにする（image_overrides.csv で指定したものは別）
  if (new Set(tied.map(z => z.x.img)).size > 1) return "";
  return scored[0].x.img;
}

module.exports = { loadCatalog, sheetToItems, resolveImages, loadOverrides };
