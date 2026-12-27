# 宅配買取店（@coco_netshop）のピックアップ買取画像を、その時点の買取価格で作る。
# GitHub Actions（build.yml）でサイトを作り直すたびに動き、dist/xpick/ に
#   today.json … 日付・カテゴリごとの今日のパターン番号と中身（GASが投稿前に読む）
#   <cat>.png  … 今日のカテゴリの画像（box / mega / sv / ss / sm / xy）
# を書き出す。パターンの中身は xpick/patterns.json（雄司さんと決めた42パターン）。
# 価格は data_sheet.json（買取表）の今の値。キャンペーン対象のカードはUP後の価格（買取サイトと同じ表示）。載せるカードが買取表から消えたら、そのカードだけ外して並べ直す。
import json, os, subprocess, sys, datetime, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = os.path.join(ROOT, 'xpick')
OUT = os.path.join(ROOT, 'dist', 'xpick')
CATS = ['box', 'mega', 'sv', 'ss', 'sm', 'xy']          # 投稿順（8:30 / 10:30 / 14:00 / 16:00 / 18:00 / 19:30）
START = datetime.date(2026, 11, 20)                        # この日を1日目としてパターンを回す
JST = datetime.timezone(datetime.timedelta(hours=9))

def load():
    d = json.load(open(os.path.join(ROOT, 'data_sheet.json'), encoding='utf-8'))
    tabs = {t['tab']: t['rows'] for t in d['tabs']}
    its = json.load(open(os.path.join(ROOT, 'dist', 'data', 'items.json'), encoding='utf-8'))['items']
    idx, bx = {}, {}
    for i in its:
        idx.setdefault((i.get('exp', '').upper(), i.get('no', ''), i['name']), i)
        if i['cat'] == 'BOX': bx.setdefault(i['name'], i)
    return tabs, idx, bx

def resolve(p, tabs, idx, bx):
    out, used = [], set()
    for s in p['items']:
        if s['tab'] == 'BOX':
            r = [r for r in tabs.get('BOX', []) if r['name'] == s['name']]
            m = bx.get(s['name'])
            if not r or not m or not m.get('img') or not r[0]['price']: continue
            out.append({**m, 'name': s['name'], 'price': r[0]['price'], 'price2': r[0].get('price2') or 0})
            continue
        cand = [r for r in tabs.get(s['tab'], []) if r['name'] == s['name'] and r['rarity'] == s['rarity'] and r['price']]
        cand.sort(key=lambda r: -r['price'])
        for r in cand:
            k = (r['exp'], r['no'], r['name'])
            if k in used: continue
            m = idx.get((r['exp'].upper(), r['no'], r['name']))
            if not m or not m.get('img'): continue
            used.add(k); out.append({**m, 'name': r['name'], 'price': r['price']}); break
    out.sort(key=lambda c: -c['price'])
    return out

def imgsrc(img, kind):
    f = os.path.basename(img)
    if kind == 'box':
        cut = os.path.join(X, 'boxcut', f)
        if os.path.exists(cut): return 'file://' + cut
    return 'file://' + os.path.join(ROOT, 'img', 'cards', f)

FONTS = os.path.join(X, 'fonts')
FONT_CSS = (
    "@font-face{font-family:'NotoJP';font-weight:400;font-display:block;"
    f"src:url('file://{FONTS}/NotoSansCJKjp-Regular.woff2') format('woff2')}}"
    "@font-face{font-family:'NotoJP';font-weight:900;font-display:block;"
    f"src:url('file://{FONTS}/NotoSansCJKjp-Black.woff2') format('woff2')}}"
)

def check_fonts():
    """日本語フォントが実際に読めるか確かめる。読めないまま画像を作ると文字が□になるので、
       ここで止める（画像を書き換えないので、GASは前日の today.json を見て投稿を見送る）。"""
    for f in ('NotoSansCJKjp-Regular.woff2', 'NotoSansCJKjp-Black.woff2'):
        p = os.path.join(FONTS, f)
        if not os.path.exists(p) or os.path.getsize(p) < 100000:
            print('NG: 日本語フォントがありません:', p); return False
    probe = os.path.join(OUT, '_fontcheck.html')
    open(probe, 'w', encoding='utf-8').write(
        '<!doctype html><html><head><meta charset="utf-8"><style>' + FONT_CSS + '</style></head>'
        '<body><span style="font-family:NotoJP;font-weight:400">漢字テストあア1</span>'
        '<span style="font-family:NotoJP;font-weight:900">漢字テストあア1</span>'
        '<script>Promise.all(['
        'document.fonts.load("400 100px NotoJP","漢字テストあア1"),'
        'document.fonts.load("900 100px NotoJP","漢字テストあア1")]).then(function(a){'
        'document.body.setAttribute("data-ok", a[0].length>0 && a[1].length>0);'
        '},function(){document.body.setAttribute("data-ok",false);});</script></body></html>')
    try:
        r = subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu',
                            '--allow-file-access-from-files', '--virtual-time-budget=4000',
                            '--dump-dom', 'file://' + probe],
                           capture_output=True, text=True, timeout=90)
        ok = 'data-ok="true"' in r.stdout
    except Exception as e:
        print('NG: フォントの確認に失敗:', e); ok = False
    finally:
        if os.path.exists(probe): os.remove(probe)
    if not ok: print('NG: 日本語フォントを読み込めませんでした（文字が□になるため中止します）')
    return ok

def upprice(i, camp): return i['sp'] if camp and (i.get('sp') or 0) > i['price'] else i['price']

# 2026-12-27 本人指示: ピックアップも買取サイト・毎朝の買取表と同じ見た目にする（枠・見出し・UP表示は render_list.py の部品をそのまま使う）
PW = 1600
def grid(n): return {1: (1, 1), 2: (2, 1), 3: (3, 1), 4: (2, 2)}.get(n, (3, 2))   # 列・段
def layout(n, kind):
    c, r = grid(n); ch = 330 if kind == 'box' else 394          # 1枠の高さ（render_list.height と同じ数字）
    z = round(min((PW - 60) / (c * 250 + (c - 1) * 10), 1290 / (r * ch + (r - 1) * 10), 3.2), 3)
    return c, z, 236 + int((r * ch + (r - 1) * 10) * z) + 14 + 62

def page(items, chip, kind, now, new, camp):
    import render_list as L
    n = len(items); c, z, h = layout(n, kind); e = html.escape
    img = lambda f, st: f'<img class="ch" src="file://{ROOT}/img/chars/{f}.webp" style="{st}">'
    if camp:
        ch = ''.join(img('xmas_' + k, f'height:128px;left:{x}px;top:{y}px') for k, (x, y) in L.XMAS); m, d = [int(x) for x in camp.split('-')[1:]]
        t, end = '<span>クリスマス</span>強化買取', f'<b class="g">{m}/{d}まで</b>'
    else: ch, t, end = img('deco_winter', 'height:190px;left:60px;top:18px') + img('chan3', 'height:190px;right:60px;top:18px'), '高額買取', ''
    css = f'.pk{{zoom:{z};width:{c * 250 + (c - 1) * 10}px;margin:0 auto;display:flex;flex-wrap:wrap;justify-content:center;gap:10px}}.pk .c{{width:250px}}.ft{{margin-top:14px}}'
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{FONT_CSS}{L.CSS}{L.DATE_CSS}{css}</style></head><body><div class="hd{" x" if camp else ""}">{ch}<img class="logo" src="file://{ROOT}/logotype.png">'
            f'<div class="t">{t}</div>{L.date_badge(now)}<div class="s"><b class="n">{e(chip)}</b><b>宅配買取</b>{end}</div></div>'
            f'<div class="pk">{"".join(L.cell(i, new, camp) for i in items)}</div>'
            f'<div class="ft">{L.datelabel(now)} {now:%H:%M}時点の価格です　載っていない{"BOX" if kind == "box" else "カード"}も買取中！</div></body></html>'), h

def main():
    now = datetime.datetime.now(JST)
    today = now.date()
    if len(sys.argv) > 1: today = datetime.date.fromisoformat(sys.argv[1])
    day = (today - START).days
    tabs, idx, bx = load()
    P = json.load(open(os.path.join(X, 'patterns.json'), encoding='utf-8'))
    os.makedirs(OUT, exist_ok=True)
    if not check_fonts(): sys.exit(1)
    import render_list as L
    now = now.replace(year=today.year, month=today.month, day=today.day)
    conf = L.load('config.json'); camp = L.campaign(conf, today.isoformat())
    new = (conf.get('xlist') or {}).get('new') or L.newest(L.load('release_order.json'))
    res = {'date': today.isoformat(), 'built': now.isoformat(timespec='seconds'), 'cats': {}}
    for ci, cat in enumerate(CATS):
        ps = sorted([p for p in P if p['cat'] == cat], key=lambda p: p['no'])
        p = ps[(day + ci) % len(ps)]       # カテゴリごとにずらして、同じ日に1枚ドンが重ならないようにする
        items = resolve(p, tabs, idx, bx)
        if not items: print(cat, 'NG: 載せるカードがありません'); continue
        kind = 'box' if cat == 'box' else 'card'
        items = sorted(items[:6], key=lambda i: -upprice(i, camp))
        cend = camp if any(upprice(i, camp) > i['price'] for i in items) else ''   # UPするカードが1枚もない日は、いつもの見出しにする
        doc, h = page(items, p['chip'], kind, now, new, cend)
        fn = os.path.join(OUT, f'{cat}.html'); png = os.path.join(OUT, f'{cat}.png')
        open(fn, 'w', encoding='utf-8').write(doc)
        r = subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
                            '--force-device-scale-factor=1', f'--window-size={PW},{h}', '--virtual-time-budget=4000', f'--screenshot={png}', 'file://' + fn],
                           capture_output=True, text=True, timeout=120)
        os.remove(fn)
        if not os.path.exists(png): print(cat, 'NG: 画像を作れませんでした', r.stderr[-300:]); continue
        typ = {1: '1card', 3: '3cards', 4: '4cards'}.get(len(p['items']), f'{len(p["items"])}cards')
        res['cats'][cat] = {'no': p['no'], 'chip': p['chip'], 'type': typ, 'count': len(items),
                            'items': [[c['name'], upprice(c, camp)] + ([c['price2']] if c.get('price2') else []) for c in items],
                            'end': cend}
        print(cat, p['no'], len(items), os.path.getsize(png))
    json.dump(res, open(os.path.join(OUT, 'today.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    try:   # 2026-12-25 キャンペーン対象のPSA10一覧（失敗しても、ほかの画像とサイトの公開は止めない）
        import render_psa; render_psa.main(now)
    except Exception as e: print('::warning::PSAキャンペーン画像を作れませんでした:', e)
    try:   # 2026-12-26 シングル・BOXの買取表画像
        import render_list; render_list.main(now)
    except Exception as e: print('::warning::シングル・BOXの買取表画像を作れませんでした:', e)

if __name__ == '__main__':
    main()
