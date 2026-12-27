# 2026-12-26 シングル・BOXの買取表画像（@coco_kaitori の毎朝の投稿用）。Googleスライドの代わりに、買取サイトの今の価格で作る。
# render.py の最後に呼ばれ、サイトを作り直すたびに dist/xpick/list/ に書き出す。
#   single_01.jpg … シリーズごと（MEGA→SV→剣盾→SM→XY→BW）／ box_01.jpg … 新しい順（シュリンク有・無を1つの枠に）
#   single.json / box.json … 日付・枚数・ファイル名（X自動投稿のGASが投稿前に読む）
# 載せるカードの基準は config.json の xlist。新弾（release_order.json の先頭）は自動で先頭に入る。
# キャンペーン（kyoka）の期間中はクリスマスの見出しとUP後の価格、期間外はいつもの見出しと通常価格になる。
import json, os, re, subprocess, math, html, datetime
import render as R

W, CW, IMG_H, COLS, ROWS, MAX_IMAGES = 1600, 250, 276, 6, 5, 20
NAMES = {'MEGA': 'MEGA', 'SV': 'スカーレット＆バイオレット', 'SS': 'ソード＆シールド', 'SM': 'サン＆ムーン', 'XY': 'XY', 'BW': 'BW'}
# 2026-12-26 本人指示: 上限の20枚まで使い、超高額とBWより前も載せる
OLD = {'L': 'LEGEND', 'DP': 'DP・DPt', 'PCG': 'ADV・PCG', 'E': 'カードe・web・VS', 'OLD': '旧裏'}
TOP = '超高額'
WD = '月火水木金土日'
e = html.escape
yen = lambda v: f'¥{v:,}'
def datelabel(now): return f'{now.month}/{now.day}({WD[now.weekday()]})'

def load(name): return json.load(open(os.path.join(R.ROOT, name), encoding='utf-8'))
def key(i): return ' '.join(x for x in (i.get('exp'), i.get('no')) if x) + '|' + i['name']
def is30(i): return i.get('exp') in ('M6a', 'MF') or '30th' in (i.get('set') or '') + i['name'] or (i.get('no') or '').endswith('/RGB')

MISS = []
def pick(cfg, new):
    its = load('dist/data/items.json')['items']
    # 画像がないものは載せない（json の miss に残し、X自動投稿がメールで知らせる）
    ok = lambda i: i.get('img') and os.path.exists(R.imgsrc(i['img'], 'card')[7:])
    MISS[:] = [i['name'] for i in its if i['price'] > 0 and not ok(i) and (new in (i.get('set'), i['name']) or i['price'] >= 100000) and i['cat'] in ('ポケモン', '旧弾', '旧裏', 'BOX')]
    its = [i for i in its if ok(i)]
    tab = {}
    for t in load('data_sheet.json')['tabs']:
        if t['tab'] in NAMES:
            for r in t['rows']:
                if r.get('pack'): tab.setdefault(r['pack'], t['tab'])
    must, no = set(cfg.get('include', [])), set(cfg.get('exclude', []))
    def ser(i):
        if (i.get('no') or '').endswith(('/M-P', '/RGB')): return 'MEGA'
        x = i.get('exp') or ''            # 同じ名前の弾がシリーズをまたぐもの（THE BEST OF XY・スタートデッキ100など）は型番で決める
        if re.match(r'(XY|CP\d)', x) or re.search(r'BEST OF XY', i.get('set') or '', re.I) or (not x and (i.get('no') or '').endswith('/171')): return 'XY'
        if x == 'SI': return 'SS'
        return tab.get(i.get('set') or '')
    # その他旧弾タブは古い順（ADV→PCG→DP→DPt→LEGEND）に並んでいるので、境目の弾で時代を分ける
    old = {}
    for t in load('data_sheet.json')['tabs']:
        if t['tab'] == 'その他旧弾':
            era = 'PCG'
            for r in t['rows']:
                if r['pack'] == '時空の創造': era = 'DP'
                if r['pack'] in ('ハートゴールドコレクション', 'ソウルシルバーコレクション'): era = 'L'
                old.setdefault(r['pack'], era)
        if t['tab'] == 'カードe':
            for r in t['rows']: old.setdefault(r['pack'], 'E')
    SFX = (('/L-P', 'L'), ('/DP-P', 'DP'), ('/DPt-P', 'DP'), ('/PCG-P', 'PCG'), ('/ADV-P', 'PCG'), ('/PLAY', 'PCG'))
    def olds(i):
        if i['cat'] == '旧裏': return 'OLD'
        n = i.get('no') or ''
        for x, k in SFX:
            if n.endswith(x) or n == x[1:]: return k
        return old.get(i.get('set') or '') if i['cat'] == '旧弾' else None
    S = [i for i in its if i['cat'] in ('ポケモン', '旧弾', '旧裏') and i['price'] > 0 and key(i) not in no and '未開封' not in i['name']]
    nt = cfg.get('top', 0); T = sorted([i for i in S if ser(i) != 'MEGA'], key=lambda i: -i['price'])[:nt]; tid = {i['id'] for i in T}
    S = [i for i in S if i['id'] not in tid]
    pages = []
    def add(name, g):
        a = 0
        for m in split(len(g)): pages.append((name, g[a:a + m])); a += m
    for s, name in {**NAMES, **OLD}.items():
        g = [i for i in S if (ser(i) if i['cat'] == 'ポケモン' else None) == s] if s in NAMES else [i for i in S if olds(i) == s and not (i['cat'] == 'ポケモン' and ser(i))]
        c = cfg['single'].get(s) or {}
        if s == 'MEGA':
            g = [i for i in g if key(i) in must or i['price'] >= (c['newMin'] if i.get('set') == new else c['min'])]
            # 新弾が増えても枚数が上限を超えないよう、max 件に収まるまで安いものから外す
            g = sorted(g, key=lambda i: (key(i) not in must and i.get('set') != new, -i['price']))[:c.get('max', 90)]
            g.sort(key=lambda i: (0 if i.get('set') == new else 1 if is30(i) else 2, -(i.get('rel') or 0) if not is30(i) else 0, -i['price']))
        else:
            g.sort(key=lambda i: (key(i) not in must, -i['price'])); g = sorted(g[:c.get('top', 30)], key=lambda i: -i['price'])
        add(name, g)
        if s == 'MEGA' and T: add(TOP, T)
    B = [i for i in its if i['cat'] == 'BOX' and i['price'] > 0 and i.get('set') in ('MEGA', 'SV', 'SS', 'SM') and i['name'] not in no]
    B.sort(key=lambda i: (0 if i['name'] == new else 1 if i['name'] == '30th CELEBRATION' else 2 if '30th' in i['name'] else 3, -i['order']))
    bp, a = [], 0
    for m in split(len(B)):
        g = B[a:a + m]; a += m; bp.append(('・'.join(x if x != 'SS' else '剣盾' for x in dict.fromkeys(i['set'] for i in g)), g))
    return pages, bp

def split(n):                           # 1枚30件以下で、行がなるべくそろうように分ける
    if not n: return []
    k = math.ceil(n / (COLS * ROWS)); rows = math.ceil(n / COLS); out = []
    for j in range(k):
        r = rows // k + (1 if j < rows % k else 0); out.append(min(r * COLS, n - sum(out)))
    return [x for x in out if x > 0]

def disp(i):
    nm = i['name'].replace('\n', ' ')
    if i['cat'] == 'BOX':
        for a, b in (('30th CELEBRATION プレミアムデッキセット', '30th プレミアムデッキ'), (' エーフィ・ブラッキー', ''), ('30th CELEBRATION FUTURISTIC BOX', '30th FUTURISTIC BOX'), ('25thANNIVERSARYCOLLECTION', '25th ANNIVERSARY')): nm = nm.replace(a, b)
        return nm.strip()
    return re.sub(r'\s*\[.*$', '', nm.split(' ／')[0])

def cell(i, new, camp):
    box = i['cat'] == 'BOX'; up = camp and (i.get('sp') or 0) > i['price']; nw = new in (i.get('set'), i['name']); nm = disp(i)
    fit = lambda x, lo, hi: max(lo, min(hi, int((CW - 14) / max(sum(1 if ord(c) > 255 else .6 for c in x), 1))))
    sub = ''
    if not box and fit(nm, 1, 23) < 14 and '(' in nm:      # 長い名前は（ ）の中を下の段に回す（版の違いで価格が変わるので省略しない）
        nm, sub = nm[:nm.index('(')].strip(), nm[nm.index('('):].replace('ブースターVMAX/シャワーズVMAX/サンダースVMAX/SA', 'イーブイ進化VMAX3種 SA')
    fs = fit(nm, 11, 23); h = 200 if box else IMG_H
    s = f'<div class="c{" u" if up else ""}{" new" if nw else ""}"><div class="im" style="height:{h}px"><img src="{R.imgsrc(i["img"], "box" if box else "card")}" style="height:{h}px;{"max-width:234px;object-fit:contain" if box else "width:198px"}">'
    if up: s += '<i class="tri"></i><b class="up">強化<small>UP</small></b>'
    if nw: s += '<span class="nw">新弾</span>'
    s += f'</div><div class="nm" style="font-size:{fs}px">{e(nm)}</div>'
    v = i['sp'] if up else i['price']; old = lambda f: f'<s style="font-size:{f}px">{yen(i["price"])}</s><em>▶</em>' if up else ''
    if box:
        s += f'<div class="pr bx"><span>{"有" if up else "シュリンク有"}</span><div>{old(15)}<b style="font-size:{(23 if v >= 100000 else 26) if up else 26 if v >= 100000 else 29}px">{yen(v)}</b></div></div>'
        s += f'<div class="pr bx p2"><span>シュリンク無</span><div><b style="font-size:26px">{yen(i["price2"]) if i.get("price2") else "―"}</b></div></div>'
    else:
        no = ' '.join(x for x in ((i.get('rarity') or '').replace('-', ''), i.get('exp') if i.get('exp') != 'PROMO' else '', i.get('no')) if x)
        if sub: no = sub if fit(sub + ' ' + no, 1, 14) < 10 else sub + ' ' + no
        s += f'<div class="no"{f' style="font-size:{fit(no, 9, 14)}px"' if sub else ""}>{e(no)}</div><div class="pr" style="height:58px">{old(19)}<b style="font-size:{(28 if v >= 100000 else 32) if up else 34 if v >= 1000000 else 36 if v >= 100000 else 40}px">{yen(v)}</b></div>'
    return s + '</div>'

CSS = f'''*{{margin:0;padding:0;box-sizing:border-box}}body{{width:{W}px;font-family:NotoJP,sans-serif;font-weight:900;color:#17305c;background:linear-gradient(180deg,#93d8f2,#d9f4fc 420px,#eefaff)}}
.hd{{position:relative;height:236px;border-top:12px solid #29b6e6;overflow:hidden}}.x{{border-top-color:#d3122f}}.hd .ch{{position:absolute}}.logo{{position:absolute;left:50%;top:4px;transform:translateX(-50%);height:68px}}
.t{{position:absolute;left:0;top:66px;width:{W}px;text-align:center;white-space:nowrap;line-height:1.2;-webkit-text-stroke:12px #fff;paint-order:stroke fill;font-size:62px;color:#0b7fb5}}.x .t{{color:#d3122f}}.t span{{font-size:42px;color:#0b7a43;margin-right:12px}}
.s{{position:absolute;left:0;top:158px;width:{W}px;display:flex;justify-content:center;gap:16px;font-size:29px;line-height:1}}.s b{{color:#fff;background:#0b7fb5;border-radius:99px;padding:9px 24px 12px}}.x .s b{{background:#d3122f}}.s b.n{{background:#17305c!important}}.s b.g{{background:#0b7a43!important}}
.gd{{display:grid;grid-template-columns:repeat({COLS},{CW}px);gap:10px;padding:0 25px}}
.c{{background:#fff;border:4px solid #a9dcef;border-radius:14px;overflow:hidden;text-align:center}}.u{{border-color:#f7d31a}}.new{{border-color:#e2336b}}
.im{{position:relative;background:#f3f8fb;display:flex;justify-content:center;overflow:hidden}}.im img{{display:block}}
.tri{{position:absolute;left:0;top:0;width:104px;height:104px;background:#e23b47;clip-path:polygon(0 0,100% 0,0 100%)}}.up{{position:absolute;left:5px;top:13px;width:64px;color:#fff;font-size:27px;line-height:1;transform:rotate(-45deg)}}.up small{{display:block;font-size:20px}}
.nw{{position:absolute;right:0;top:0;background:#e2336b;color:#fff;font-size:21px;line-height:1.1;padding:3px 10px 6px;border-radius:0 0 0 12px}}
.nm{{height:34px;line-height:34px;white-space:nowrap;overflow:hidden}}.no{{height:18px;line-height:17px;font-size:14px;color:#55677c;font-weight:400;white-space:nowrap;overflow:hidden}}
.pr{{background:#e8f7fd;display:flex;align-items:center;justify-content:center;gap:4px;white-space:nowrap;line-height:1.25}}.pr b{{color:#d3122f}}.pr s{{color:#5d6b78;font-weight:400}}.pr em{{font-style:normal;font-size:15px;color:#d3122f}}.u .pr{{background:linear-gradient(180deg,#fffbe0,#fff1a8)}}
.bx{{justify-content:space-between;height:44px;padding:0 9px;border-top:1px solid #d4e8f0}}.bx div{{display:flex;align-items:center;gap:3px}}.bx span{{border-radius:5px;padding:2px 6px 4px;color:#fff;background:#0b7fb5;font-size:15px}}.c .p2{{background:#fff}}.p2 span{{background:#6b7884}}.p2 b{{color:#17305c}}
.ft{{height:62px;line-height:58px;text-align:center;font-size:21px}}'''
# 見出しの日付（PSAの画像 render_psa.py でも使う）
DATE_CSS = '''.dt{position:absolute;left:1052px;top:20px;width:134px;height:124px;border-radius:18px;background:#fff;border:5px solid #17305c;text-align:center;overflow:hidden;color:#17305c;line-height:1}.dt i{display:block;font-style:normal;background:#17305c;color:#fff;font-size:20px;padding:4px 0 7px}.dt b{display:block;font-size:42px;margin-top:7px;letter-spacing:-1px}.dt small{display:block;font-size:21px;margin-top:4px}'''
def date_badge(now): return f'<div class="dt"><i>買取価格</i><b>{now.month}/{now.day}</b><small>{WD[now.weekday()]}曜日</small></div>'

XMAS = list(zip(['leaf', 'pachi', 'fire', 'yagi', 'angel', 'cake'], [(14, 4), (128, 88), (272, 12), (1196, 8), (1326, 84), (1456, 10)]))
def page(items, name, kind, k, n, now, new, camp):
    img = lambda f, st: f'<img class="ch" src="file://{R.ROOT}/img/chars/{f}.webp" style="{st}">'
    if camp:
        ch = ''.join(img('xmas_' + c, f'height:128px;left:{x}px;top:{y}px') for c, (x, y) in XMAS); m, d = [int(x) for x in camp.split('-')[1:]]
        t, chips = '<span>クリスマス</span>強化買取', f'<b>{kind}買取表</b><b class="g">{m}/{d}まで</b>'
    else: ch = img('deco_winter', 'height:190px;left:60px;top:18px') + img('chan3', 'height:190px;right:60px;top:18px'); t, chips = f'{kind}買取表', ''
    return (f'<!doctype html><meta charset="utf-8"><style>{R.FONT_CSS}{CSS}{DATE_CSS}</style><div class="hd{" x" if camp else ""}">{ch}<img class="logo" src="file://{R.ROOT}/logotype.png">'
            f'<div class="t">{t}</div>{date_badge(now)}<div class="s"><b class="n">{e(name)}</b>{chips}</div></div>'
            f'<div class="gd">{"".join(cell(i, new, camp) for i in items)}</div><div class="ft">{datelabel(now)} {now:%H:%M}時点の価格です（{k}/{n}）　載っていない{"BOX" if kind == "BOX" else "カード"}も買取中！</div>')

def campaign(conf, today):   # クリスマスの見出し・UP後の価格を出す期間なら終了日、期間外は ''（render.py のピックアップでも使う）
    ky = conf.get('kyoka') or {}
    return ky['end'] if ky.get('on') and (ky.get('banner') or {}).get('style') == 'xmas' and ky.get('end') and ky.get('start', '') <= today <= ky['end'] else ''

def height(items, kind): return 236 + math.ceil(len(items) / COLS) * ((8 + 200 + 34 + 88) if kind == 'BOX' else (8 + IMG_H + 34 + 18 + 58)) + (math.ceil(len(items) / COLS) - 1) * 10 + 62

def main(now=None):
    now = now or datetime.datetime.now(R.JST); today = now.date().isoformat(); conf = load('config.json'); cfg = conf.get('xlist') or {}
    out = os.path.join(R.OUT, 'list'); os.makedirs(out, exist_ok=True)
    for f in os.listdir(out): os.remove(os.path.join(out, f))
    if not cfg.get('on'): print('list: 停止中'); return
    camp = campaign(conf, today)
    new = load('release_order.json'); new = cfg.get('new') or newest(new)
    single, box = pick(cfg, new)
    for lab, kind, pages in (('single', 'シングル', single), ('box', 'BOX', box)):
        allit = [i for _, g in pages for i in g]
        if not pages or len(pages) > MAX_IMAGES: raise RuntimeError(f'{kind}: 画像が{len(pages)}枚です（1〜{MAX_IMAGES}枚にする）')
        if len({i['id'] for i in allit}) != len(allit): raise RuntimeError(f'{kind}: 同じものが2回入っています')
        for k, (name, g) in enumerate(pages, 1):
            fn, png = os.path.join(out, 'p.html'), os.path.join(out, f'{lab}_{k:02}.png')
            open(fn, 'w', encoding='utf-8').write(page(g, name, kind, k, len(pages), now, new, camp))
            r = subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', '--force-device-scale-factor=1',
                                f'--window-size={W},{height(g, kind)}', '--virtual-time-budget=4000', f'--screenshot={png}', 'file://' + fn], capture_output=True, text=True, timeout=120)
            if os.environ.get('KEEP_HTML'): os.replace(fn, png[:-4] + '.html')
            else: os.remove(fn)
            if not os.path.exists(png): raise RuntimeError('画像を作れませんでした ' + r.stderr[-200:])
    js = "const s=require('sharp'),f=require('fs'),d=process.argv[1];(async()=>{for(const n of f.readdirSync(d).filter(x=>x.endsWith('.png')).sort()){await s(d+'/'+n).jpeg({quality:88,chromaSubsampling:'4:4:4'}).toFile(d+'/'+n.replace('.png','.jpg'));f.unlinkSync(d+'/'+n)}})().catch(e=>{console.error(e);process.exit(1)})"
    subprocess.run(['node', '-e', js, out], check=True, cwd=R.ROOT, timeout=240)
    for lab, pages in (('single', single), ('box', box)):
        files = [{'name': f, 'size': os.path.getsize(os.path.join(out, f))} for f in sorted(os.listdir(out)) if f.startswith(lab + '_') and f.endswith('.jpg')]
        if len(files) != len(pages) or any(f['size'] > 5 * 1024 * 1024 or f['size'] < 50000 for f in files): raise RuntimeError('画像の点検でNG')
        al = [i for _, g in pages for i in g]; n = len(al)
        up = int(max([i['sp'] / i['price'] for i in al if camp and (i.get('sp') or 0) > i['price']] or [1]) * 100 + 1e-6) - 100   # 載せた中でいちばん上がる率（切り捨て）
        json.dump({'date': today, 'built': now.isoformat(timespec='seconds'), 'end': camp, 'count': n, 'up': up, 'new': new if any(new in (i.get('set'), i['name']) for i in al) else '', 'miss': MISS[:20], 'files': files}, open(os.path.join(out, lab + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(lab, n, '件 /', len(files), '枚', [(nm, len(g), g[0]['price'], g[-1]['price'], sum(1 for i in g if camp and (i.get('sp') or 0) > i['price'])) for nm, g in pages])

def newest(ro):
    for v in ro.values() if isinstance(ro, dict) else [ro]:
        if isinstance(v, list) and v and isinstance(v[0], list): return v[0][0]
    raise RuntimeError('release_order.json の先頭（新弾）が読めません')

if __name__ == '__main__':
    os.makedirs(R.OUT, exist_ok=True)
    if not R.check_fonts(): raise SystemExit(1)
    main()
