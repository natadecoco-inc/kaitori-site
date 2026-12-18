// 買取表の「最新順」：release_order.json の弾の並びから、商品ごとに rel（大きいほど新しい）を付ける。
// PSA は同じカードの素体（シングル）を探して pr（素体の id）を付け、画面側で「PSA → 素体」と並べて出す（2026-12-19）
const nk = s => String(s || "").normalize("NFKC").replace(/é/g, "e").replace(/[\s　・、,&「」『』]/g, "").toLowerCase();
// 弾に入らないカード（プロモ・デッキ・スペシャルBOXなど）の置き場所
const PROMO = { "M-P": "@MEGA", "SV-P": "@SV", "S-P": "@SS", "SM-P": "@SM", "XY-P": "@XY", "BW-P": "@BW", "L-P": "@LEGEND", "DP-P": "@DP", "DPT-P": "@DP", "PCG-P": "@ADV", "ADV-P": "@ADV", "PLAY": "@ADV", "PPP": "@DP" };
const TAB = { "MEGA": "@MEGA", "SV": "@SV", "SS": "@SS", "SM": "@SM", "XY": "@XY", "BW": "@BW", "その他旧弾": "@ADV", "カードe": "@カードe", "旧裏": "@旧裏" };

function addRelease(items, sets, catalog) {
  const N = sets.length, byName = new Map(), byCode = new Map(), names = [];
  sets.forEach(([name, ...codes], i) => {
    const r = N - i;
    if (name[0] === "@") { byName.set(name, r); return; }
    const k = nk(name); if (!byName.has(k)) byName.set(k, r);
    names.push([k, r]); codes.forEach(c => byCode.set(c.toLowerCase(), r));
  });
  names.sort((a, b) => b[0].length - a[0].length);
  const newest = Math.max(0, ...[...byCode.keys()].map(c => (c.match(/^m(\d+)/) || [])[1] || 0).map(Number));
  const codeRel = e => {
    const c = String(e || "").trim().toLowerCase(); if (!c || String(e).trim() === "sC") return 0;   // sC＝ソード＆シールドのスターター。SC（シャイニーコレクション）と別物
    if (byCode.has(c)) return byCode.get(c);
    // 表にまだ足していない新弾（M8、M8a、M9…）は、いちばん上に出す
    const m = c.match(/^m(\d+)([a-z]?)/); if (m && +m[1] >= newest) return N + 1 + (+m[1] - newest) * 2 + (m[2] === "a" ? 1 : 0);
    return 0;
  };
  const inName = s => { const k = nk(s).replace(/megaドリーム/, "メガドリーム"); const h = names.find(([n]) => n.length >= 3 && k.includes(n)); return h ? h[1] : 0; };
  const catExp = it => { const k = nk(it.name).replace(/\(.*?\)/g, ""); const c = it.no ? (catalog.byNoList.get(it.no) || []).find(x => nk(x.name).replace(/\(.*?\)/g, "") === k) : null; return c ? c.exp : ""; };
  const relOf = it => {
    if (it.cat === "汎用") return 0;
    if (it.cat === "BOX") return inName(it.name) || byName.get(TAB[it.set]) || 0.5;   // BOXは名前に弾の名前が入っていればその弾、なければ区分（MEGA・SVなど）の後ろ
    if (it.cat !== "旧裏" && it.cat !== "旧弾") { const c = codeRel(it.exp); if (c && !(nk(it.set) && byName.has(nk(it.set)) && /^(xy|bw)/i.test(it.exp))) return c; }   // XY・BWは同じ型番に弾が2つあるので名前を優先
    const n = it.set ? byName.get(nk(it.set)) : 0; if (n) return n;
    const p = String(it.no + " " + it.exp).toUpperCase().match(/\b(M-P|SV-P|S-P|SM-P|XY-P|BW-P|DPT-P|DP-P|L-P|PCG-P|ADV-P|PLAY|PPP)\b/); if (p) return byName.get(PROMO[p[1]]) || 0.5;
    if (TAB[it.tab]) return byName.get(TAB[it.tab]) || 0.5;
    return codeRel(catExp(it)) || 0.5;
  };
  const key = i => [nk(i.name), nk(i.no), nk(i.exp)].join("|"), raw = new Map();
  items.forEach(i => { if (i.cat === "PSA") return; i.rel = relOf(i); if (i.cat !== "BOX" && i.cat !== "汎用" && !raw.has(key(i))) raw.set(key(i), i); });
  let pair = 0;
  items.forEach(i => { if (i.cat !== "PSA") return; const r = raw.get(key(i)); if (r) { i.pr = r.id; i.rel = r.rel; pair++; } else i.rel = relOf(i); });
  return pair;
}
module.exports = { addRelease };
