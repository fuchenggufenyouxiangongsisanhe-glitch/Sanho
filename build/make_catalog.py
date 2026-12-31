#!/usr/bin/env python3
"""Make an e-catalogue (a set of square page images) for a product series from its content files.

  python build/make_catalog.py 124 99        # series ids (file names in content/series)
  python build/make_catalog.py --missing     # every series that has no catalogue yet

Pages go to media/catalogs/<n>/ and the entry to content/catalogs/<n>.json, so the
catalogue shows up in the admin and on the site like the hand-made ones."""
import json, os, re, sys, datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps
Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE) + '/'
S = 1600                                  # page size in px (square, like the earlier catalogues)
INK, SOFT, LINE, PAPER, ORANGE = (51, 51, 51), (140, 140, 140), (222, 220, 215), (244, 242, 238), (242, 106, 27)
TYPES = {'floor-wall': ('地壁兩用磚', 'FLOOR & WALL'), 'floor': ('地磚', 'FLOOR'), 'exterior': ('外牆磚', 'EXTERIOR WALL'),
         'stair': ('樓梯磚', 'STAIR'), 'hexagon': ('六角磚', 'HEXAGON')}

def font(size, weight=400, latin=False):
    f = ImageFont.truetype(HERE + ('/fonts/Jost.ttf' if latin else '/fonts/NotoSansTC.ttf'), size)
    f.set_variation_by_axes([weight]); return f
def is_latin(s): return all(ord(c) < 0x2000 for c in s)
def text(d, xy, s, size, weight=400, fill=INK, anchor='la', spacing=0):
    """Draw text with optional letter spacing; Latin strings use Jost, others Noto Sans TC. Returns width."""
    f = font(size, weight, latin=is_latin(s))
    if not spacing:
        d.text(xy, s, font=f, fill=fill, anchor=anchor); return d.textlength(s, font=f)
    w = sum(d.textlength(c, font=f) for c in s) + spacing * (len(s) - 1)
    x, y = xy
    if anchor[0] == 'm': x -= w / 2
    elif anchor[0] == 'r': x -= w
    for c in s:
        d.text((x, y), c, font=f, fill=fill, anchor='l' + anchor[1]); x += d.textlength(c, font=f) + spacing
    return w
def load(p):
    if not p: return None
    try:
        im = ImageOps.exif_transpose(Image.open(REPO + p.lstrip('/')))
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.getchannel('A')); return bg
        return im.convert('RGB')
    except Exception: return None
def cover_fit(im, w, h): return ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.5))
def contain(im, w, h):
    im = im.copy(); im.thumbnail((w, h), Image.LANCZOS); return im
def shade(page, top=0.0, bottom=0.78):
    g = Image.new('L', (1, S))
    for y in range(S):
        t = y / S
        a = top * max(0, 1 - t / 0.3) + bottom * max(0, (t - 0.42) / 0.58) ** 1.4
        g.putpixel((0, y), int(255 * min(1, a)))
    page.paste(Image.new('RGB', (S, S), (20, 20, 20)), mask=g.resize((S, S)))
def logo(page, xy, light, h=96):
    lg = Image.open(HERE + ('/static/brand/logo-light.png' if light else '/static/brand/logo.png')).convert('RGBA')
    lg = lg.resize((int(lg.width * h / lg.height), h), Image.LANCZOS); page.paste(lg, xy, lg)
def footer(page, d, series_name, n):
    d.line((110, S - 150, S - 110, S - 150), fill=LINE, width=2)
    logo(page, (104, S - 132), False, 84)
    text(d, (S - 110, S - 92), f'{series_name}　{n:02d}', 26, 300, SOFT, 'rm', 3)
    text(d, (S / 2, S - 92), '圖片僅供參考，正確色澤請以現品為準', 24, 300, SOFT, 'mm', 2)

def spec_of(p):
    out = []
    for line in p.get('spec') or []:
        line = line.strip()
        if line.startswith('※'): continue
        m = re.match(r'^([^：:]{1,8})[：:]\s*(.+)$', line)
        if m: out.append((m.group(1), m.group(2)))
        elif re.search(r'片\s*/\s*箱', line): out.append(('裝箱', line))
        elif re.search(r'公斤', line): out.append(('箱重', line))
        elif re.search(r'片\s*/\s*坪', line): out.append(('每坪', line))
        elif re.search(r'\d\s*[xX×*]\s*\d', line): out.append(('尺寸', line.lstrip('＊*')))
    seen, res = set(), []
    for k, v in out:
        if k not in seen: seen.add(k); res.append((k, v))
    return res[:4]

def page_cover(se, prods, hero, faces=None):
    page = Image.new('RGB', (S, S), PAPER); d = ImageDraw.Draw(page)
    tname, ten = TYPES.get(se.get('type'), ('磁磚', 'TILE'))
    if hero:
        page.paste(cover_fit(hero, S, S)); shade(page, 0.45, 0.82); d = ImageDraw.Draw(page)
        logo(page, (110, 96), True, 110); fg, sub = (255, 255, 255), (235, 235, 235)
        y = S - 470
    else:
        logo(page, (110, 96), False, 110); fg, sub = INK, SOFT; y = S - 470
        big = max((f for f in faces if f), key=lambda f: f.width * f.height, default=None) if faces else None
        if big:
            im = ImageOps.contain(big, (min(S - 220, big.width * 2), min(740, big.height * 2)), Image.LANCZOS)
            page.paste(im, ((S - im.width) // 2, 300 + (740 - im.height) // 2))
    text(d, (114, y), ten, 30, 400, ORANGE, 'la', 9)
    name = se['name']
    size = 150 if len(name) <= 5 else 118 if len(name) <= 8 else 88
    text(d, (106, y + 62), name, size, 300, fg, 'la', 10)
    d.line((114, y + 62 + size + 56, 214, y + 62 + size + 56), fill=ORANGE, width=4)
    info = '　'.join(x for x in [tname, re.sub(r'x', '×', se.get('size') or ''), f'{len(prods)} 款'] if x)
    text(d, (114, y + 62 + size + 92), info, 34, 300, sub, 'la', 4)
    text(d, (S - 110, S - 96), f"{se.get('brand') or '三和磁磚'} · 電子目錄 {datetime.date.today():%Y.%m}", 24, 300, sub, 'rm', 3)
    return page

def page_product(se, p, face, n):
    page = Image.new('RGB', (S, S), 'white'); d = ImageDraw.Draw(page)
    text(d, (110, 120), TYPES.get(se.get('type'), ('', 'TILE'))[1], 24, 400, ORANGE, 'lm', 8)
    text(d, (S - 110, 120), se['name'], 28, 300, SOFT, 'rm', 6)
    box = (110, 190, S - 110, 990)
    if face:
        im = contain(face, box[2] - box[0], box[3] - box[1])
        x = box[0] + (box[2] - box[0] - im.width) // 2; y = box[1] + (box[3] - box[1] - im.height) // 2
        page.paste(im, (x, y)); d.rectangle((x - 1, y - 1, x + im.width, y + im.height), outline=LINE, width=2)
    else:
        d.rectangle(box, fill=PAPER)
    y = 1080
    text(d, (110, y - 20), p.get('name') or p.get('no') or '', 96, 300, INK, 'la', 4)
    specs = spec_of(p)
    if not any(k == '尺寸' for k, v in specs) and se.get('size'): specs = [('尺寸', se['size'])] + specs[:3]
    x = 110; y2 = y + 150
    colw = (S - 220) // max(4, len(specs) or 1)
    for k, v in specs:
        text(d, (x, y2 - 6), k, 26, 400, SOFT, 'la', 4)
        f = 38
        while f > 18 and d.textlength(v, font=font(f, 400)) > colw - 30: f -= 2
        text(d, (x, y2 + 38), v, f, 400, INK, 'la')
        x += colw
    tags = [t for t in (p.get('features') or [])][:5]; sp = '、'.join(p.get('spaces') or [])
    yy = y2 + 118; x = 110
    for t in tags:
        w = d.textlength(t, font=font(28, 400)) + 48
        if x + w > S - 110: break
        d.rectangle((x, yy, x + w, yy + 58), fill=PAPER); text(d, (x + 24, yy + 29), t, 28, 400, INK, 'lm'); x += w + 12
    if sp and x + d.textlength('適用　' + sp, font=font(26, 300)) + 40 < S - 110: text(d, (S - 110, yy + 29), '適用　' + sp, 26, 300, SOFT, 'rm', 1)
    footer(page, d, se['name'], n); return page

def page_scene(se, names, scene, n):
    page = Image.new('RGB', (S, S), 'white'); d = ImageDraw.Draw(page)
    page.paste(cover_fit(scene, S, S - 190), (0, 0))
    text(d, (110, S - 95), '空間示意', 24, 400, ORANGE, 'lm', 8)
    text(d, (290, S - 95), '、'.join(names), 34, 300, INK, 'lm', 3)
    text(d, (S - 110, S - 95), f"{se['name']}　{n:02d}", 26, 300, SOFT, 'rm', 3)
    return page

def page_overview(se, items, n):
    page = Image.new('RGB', (S, S), PAPER); d = ImageDraw.Draw(page)
    text(d, (110, 150), 'COLLECTION', 24, 400, ORANGE, 'lm', 8)
    text(d, (110, 235), f"{se['name']} 全系列", 64, 300, INK, 'lm', 6)
    cols = 2 if len(items) <= 4 else 3 if len(items) <= 9 else 4
    rows = -(-len(items) // cols); gx = 40
    cw = (S - 220 - gx * (cols - 1)) // cols; ch = min(cw, (S - 360 - 190 - 70 * rows) // rows)
    for i, (p, face) in enumerate(items):
        x = 110 + (i % cols) * (cw + gx); y = 340 + (i // cols) * (ch + 78)
        d.rectangle((x, y, x + cw, y + ch), fill='white')
        if face:
            im = contain(face, cw - 24, ch - 24); page.paste(im, (x + (cw - im.width) // 2, y + (ch - im.height) // 2))
        text(d, (x, y + ch + 36), p.get('name') or '', 32, 400, INK, 'lm', 2)
    footer(page, d, se['name'], n); return page

def make(sid):
    se = json.load(open(f'{REPO}content/series/{sid}.json', encoding='utf-8'))
    prods = []
    for f in sorted(os.listdir(REPO + 'content/products')):
        p = json.load(open(REPO + 'content/products/' + f, encoding='utf-8'))
        if str(p.get('series')) == str(sid): prods.append(p)
    prods.sort(key=lambda p: (p.get('order') or 999, p.get('name') or ''))
    if not prods: print('skip (no products):', sid); return None
    nums = [int(f[:-5]) for f in os.listdir(REPO + 'content/catalogs') if f[:-5].isdigit()]
    cid = max(nums + [0]) + 1
    out = f'media/catalogs/{cid}/'; os.makedirs(REPO + out, exist_ok=True)
    faces = [load(p.get('brick')) or load(p.get('cover')) for p in prods]
    scenes = {}
    for p in prods:
        im = load(p.get('scene'))
        if im and im.width >= 1200: scenes.setdefault(p['scene'], [im, []])[1].append(p.get('name'))
    hero = next(iter(scenes.values()))[0] if scenes else None
    pages = [page_cover(se, prods, hero, faces)]
    shown = set()
    for p, face in zip(prods, faces):
        pages.append(page_product(se, p, face, len(pages) + 1))
        sc = p.get('scene')
        if sc in scenes and sc not in shown:
            shown.add(sc); pages.append(page_scene(se, scenes[sc][1], scenes[sc][0], len(pages) + 1))
    if len(prods) > 1: pages.append(page_overview(se, list(zip(prods, faces)), len(pages) + 1))
    paths = []
    for i, pg in enumerate(pages):
        path = f'{out}{i + 1:02d}.jpg'; pg.save(REPO + path, quality=88, optimize=True); paths.append('/' + path)
    cat = '樓梯磚' if se.get('type') == 'stair' else '六角磚' if se.get('type') == 'hexagon' else \
          ('石質外牆磚' if '石質' in (se.get('category') or '') else '石英外牆磚') if se.get('type') == 'exterior' else '石英磚'
    json.dump(dict(title=f"六角磚 {se['name']} 系列" if se['name'] in ('A', 'B') else se['name'], category=cat, date=f'{datetime.date.today():%Y-%m}', cover=paths[0], pages=paths[1:], series=str(sid)),
              open(f'{REPO}content/catalogs/{cid}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print(f'catalogue {cid}: {se["name"]}  {len(pages)} pages'); return cid

if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['--missing']:
        have = [json.load(open(REPO + 'content/catalogs/' + f, encoding='utf-8')) for f in os.listdir(REPO + 'content/catalogs')]
        titles = [re.sub(r'\s', '', c.get('title', '')) for c in have]; linked = {str(c.get('series')) for c in have if c.get('series')}
        args = []
        for f in sorted(os.listdir(REPO + 'content/series'), key=lambda f: int(f[:-5]) if f[:-5].isdigit() else 0):
            se = json.load(open(REPO + 'content/series/' + f, encoding='utf-8')); n = re.sub(r'\s', '', se['name'])
            if f[:-5] in linked or any(t and (t in n or n in t) for t in titles): continue
            args.append(f[:-5])
    for a in args: make(a)
