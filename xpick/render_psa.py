# 2026-12-25 強化買取キャンペーンの対象PSA10だけを並べた画像（@coco_kaitori の毎朝のPSA投稿用）。
# render.py の最後に呼ばれ、サイトを作り直すたびに「今のキャンペーン価格」で作る。
#   dist/xpick/psa/01.jpg … シリーズごと（MEGA→SV→剣盾→SM）・高い順。見た目は買取サイトのUP表示と同じ（赤い三角・元の価格 ▶ UP後の価格）
#   dist/xpick/psa/psa.json … 日付・枚数・期間・ファイル名（X自動投稿のGASが投稿前に読む）
# config.json の kyoka が off・期間外・対象なしのときは count:0 だけ書く（GASはいつものPSA画像に戻る）。
import json, os, re, subprocess, math, html, datetime
import render as R
import render_list as L

COLS, ROWS, MAX_IMAGES = 6, 5, 20      # 1枚に最大30件。Xの1投稿に載せられるのは20枚まで
W, CW, GAP, PADX = 1600, 250, 10, 25
CELL_H, HEAD_H, FOOT_H = 408, 236, 58
CHARS = ['leaf', 'pachi', 'fire', 'yagi', 'angel', 'cake']

def series(i):
    e, n = i.get('exp') or '', i.get('no') or ''
    if re.match(r'(SV|151C)', e, re.I) or n.endswith('/SV-P'): return 1
    if re.match(r'M(\d|[A-Z])', e) or n.endswith('/M-P'): return 0
    if re.match(r'SM', e, re.I) or n.endswith('/SM-P') or i.get('set') == 'ミラクルツイン': return 3
    return 2
NAMES = ['MEGA', 'スカーレット＆バイオレット', 'ソード＆シールド', 'サン＆ムーン']

def split(n, size):                     # n件を size 以下で、なるべく均等（行の端数が出にくいように COLS の倍数）に分ける
    k = math.ceil(n / size); rows = math.ceil(n / COLS); out = []
    for j in range(k):
        r = rows // k + (1 if j < rows % k else 0); out.append(min(r * COLS, n - sum(out)))
    return [x for x in out if x > 0]

def cell(i):
    e = html.escape; nm = i['name']; no = ' '.join(x for x in (i.get('exp') if i.get('exp') != 'PROMO' else '', i.get('no')) if x)
    nm = re.sub(r'\s*\[.*$', '', nm.split(' ／')[0]); w = sum(1 if ord(c) > 255 else .56 for c in nm)
    fs = max(14, min(23, int((CW - 14) / max(w, 1))))
    o, p = f"¥{i['price']:,}", f"¥{i['sp']:,}"
    return (f'<div class="c"><div class="im"><img src="{R.imgsrc(i["img"], "card")}"><i class="tri"></i><b class="up">強化<small>UP</small></b><img class="psa" src="file://{R.ROOT}/img/psa10.webp"></div>'
            f'<div class="nm" style="font-size:{fs}px">{e(nm)}</div><div class="no">{e(no)}</div>'
            f'<div class="pr"><s>{o}</s><em>▶</em><b{' style="font-size:30px"' if i['sp'] >= 100000 else ''}>{p}</b></div></div>')

CSS = f'''*{{margin:0;padding:0;box-sizing:border-box}}body{{width:{W}px;font-family:NotoJP,sans-serif;font-weight:900;color:#17305c;background:linear-gradient(180deg,#93d8f2,#d9f4fc 420px,#eefaff)}}
.hd{{position:relative;height:{HEAD_H}px;border-top:12px solid #d3122f;overflow:hidden}}.hd .ch{{position:absolute;height:128px}}
.logo{{position:absolute;left:50%;top:4px;transform:translateX(-50%);height:68px}}
.t{{position:absolute;left:0;top:66px;width:{W}px;text-align:center;white-space:nowrap;line-height:1.2;-webkit-text-stroke:12px #fff;paint-order:stroke fill;font-size:62px;color:#d3122f}}.t span{{font-size:42px;color:#0b7a43;margin-right:12px}}
.s{{position:absolute;left:0;top:158px;width:{W}px;display:flex;justify-content:center;align-items:center;gap:16px;font-size:29px;line-height:1}}.s b{{color:#fff;background:#d3122f;border-radius:99px;padding:9px 24px 12px}}.s b.g{{background:#0b7a43}}.s b.n{{background:#17305c}}
.g6{{display:grid;grid-template-columns:repeat({COLS},{CW}px);gap:{GAP}px;padding:0 {PADX}px}}
.c{{height:{CELL_H - GAP}px;background:#fff;border:4px solid #f7d31a;border-radius:14px;overflow:hidden;text-align:center;display:flex;flex-direction:column}}
.im{{position:relative;height:276px;background:#f3f8fb;flex:none}}.im img{{height:276px;width:198px;object-fit:fill;display:block;margin:0 auto}}
.tri{{position:absolute;left:0;top:0;width:104px;height:104px;background:#e23b47;clip-path:polygon(0 0,100% 0,0 100%)}}.up{{position:absolute;left:5px;top:13px;width:64px;color:#fff;font-size:27px;line-height:1;transform:rotate(-45deg)}}.up small{{display:block;font-size:20px}}
.im .psa{{position:absolute;right:2px;top:2px;width:68px;height:auto;margin:0;object-fit:contain}}
.nm{{height:30px;line-height:30px;white-space:nowrap;overflow:hidden;padding:0 3px}}.no{{height:17px;line-height:17px;font-size:14px;color:#66788c;font-weight:400}}
.pr{{flex:1;background:linear-gradient(180deg,#fffbe0,#fff1a8);display:flex;align-items:center;justify-content:center;gap:4px;white-space:nowrap;line-height:1}}.pr s{{font-size:17px;color:#6b7884;font-weight:400}}.pr em{{font-style:normal;font-size:13px;color:#d3122f}}.pr b{{font-size:33px;color:#d3122f;letter-spacing:-1px}}
.ft{{height:{FOOT_H}px;line-height:{FOOT_H - 6}px;text-align:center;font-size:21px}}'''

def page(items, name, k, n, date, md, end, up):   # date: 見出しの日付（2026-12-26 本人指示）
    pos = [(14, 4), (128, 88), (272, 12), (1196, 8), (1326, 84), (1456, 10)]
    ch = ''.join(f'<img class="ch" src="file://{R.ROOT}/img/chars/xmas_{c}.webp" style="left:{x}px;top:{y}px">' for c, (x, y) in zip(CHARS, pos))
    return (f'<!doctype html><meta charset="utf-8"><style>{R.FONT_CSS}{CSS}{L.DATE_CSS}</style><div class="hd">{ch}<img class="logo" src="file://{R.ROOT}/logotype.png">'
            f'<div class="t"><span>クリスマス</span>強化買取</div>{date}<div class="s"><b class="n">{html.escape(name)}</b><b>PSA10 最大{up}%UP</b><b class="g">{end}まで</b></div></div>'
            f'<div class="g6">{"".join(cell(i) for i in items)}</div><div class="ft">{md}時点の価格です（{k}/{n}）　載っていないカードも買取中！</div>')

def main(now=None):
    now = now or datetime.datetime.now(R.JST); today = now.date().isoformat()
    out = os.path.join(R.OUT, 'psa'); os.makedirs(out, exist_ok=True)
    for f in os.listdir(out): os.remove(os.path.join(out, f))
    ky = json.load(open(os.path.join(R.ROOT, 'config.json'), encoding='utf-8')).get('kyoka') or {}
    res = {'date': today, 'built': now.isoformat(timespec='seconds'), 'start': ky.get('start', ''), 'end': ky.get('end', ''), 'count': 0, 'files': []}
    def save(): json.dump(res, open(os.path.join(out, 'psa.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 期間を決めていないキャンペーン・クリスマス以外のデザインのときは作らない（見出しがクリスマス用のため）
    if not (ky.get('on') and (ky.get('banner') or {}).get('style') == 'xmas' and ky.get('end') and ky.get('start', '') <= today <= ky['end']): save(); print('psa: キャンペーン期間外'); return
    its = json.load(open(os.path.join(R.ROOT, 'dist', 'data', 'items.json'), encoding='utf-8'))['items']
    P = [i for i in its if i['cat'] == 'PSA' and i.get('pk') and (i.get('sp') or 0) > i['price']]
    miss = [i['name'] for i in P if not (i.get('img') and os.path.exists(R.imgsrc(i['img'], 'card')[7:]))]
    if miss: raise RuntimeError('画像のないカードがあります: ' + '、'.join(miss[:5]))
    G = [sorted([i for i in P if series(i) == s], key=lambda i: (-i['sp'], i['name'])) for s in range(4)]
    pages = []
    for s, g in enumerate(G):
        a = 0
        for m in split(len(g), COLS * ROWS) if g else []: pages.append((NAMES[s], g[a:a + m])); a += m
    if len(pages) > MAX_IMAGES: raise RuntimeError(f'画像が{len(pages)}枚になり、1投稿の上限を超えます')
    y, m, d = ky['end'].split('-'); up = round((max(r[2] for r in ky['psa']) - 1) * 100); files = []
    for k, (name, items) in enumerate(pages, 1):
        fn, png = os.path.join(out, 'p.html'), os.path.join(out, f'{k:02}.png')
        open(fn, 'w', encoding='utf-8').write(page(items, name, k, len(pages), L.date_badge(now), f'{now.month}/{now.day} {now:%H:%M}', f'{int(m)}/{int(d)}', up))
        h = HEAD_H + math.ceil(len(items) / COLS) * CELL_H - GAP + FOOT_H
        r = subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', '--force-device-scale-factor=1',
                            f'--window-size={W},{h}', '--virtual-time-budget=4000', f'--screenshot={png}', 'file://' + fn], capture_output=True, text=True, timeout=120)
        os.remove(fn)
        if not os.path.exists(png): raise RuntimeError('画像を作れませんでした ' + r.stderr[-200:])
    # Xの上限（1枚5MB）に収まるようJPEGにする
    js = "const s=require('sharp'),f=require('fs'),d=process.argv[1];(async()=>{for(const n of f.readdirSync(d).filter(x=>x.endsWith('.png')).sort()){await s(d+'/'+n).jpeg({quality:88,chromaSubsampling:'4:4:4'}).toFile(d+'/'+n.replace('.png','.jpg'));f.unlinkSync(d+'/'+n)}})().catch(e=>{console.error(e);process.exit(1)})"
    subprocess.run(['node', '-e', js, out], check=True, cwd=R.ROOT, timeout=120)
    files = [{'name': f, 'size': os.path.getsize(os.path.join(out, f))} for f in sorted(os.listdir(out)) if f.endswith('.jpg')]
    if len(files) != len(pages) or any(f['size'] > 5 * 1024 * 1024 or f['size'] < 50000 for f in files): raise RuntimeError('画像の点検でNG')
    res.update(count=len(P), up=up, files=files); save()
    print('psa:', len(P), '件 /', len(files), '枚', [f['size'] // 1024 for f in files])

if __name__ == '__main__':
    os.makedirs(R.OUT, exist_ok=True)
    if not R.check_fonts(): raise SystemExit(1)
    main()
