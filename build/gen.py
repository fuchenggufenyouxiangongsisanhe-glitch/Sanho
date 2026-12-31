#!/usr/bin/env python3
"""Static site generator for the SANHO 三和磁磚 website.
Reads content/*.json and media/ (both edited through the /admin backend) and writes the site to dist/."""
import json, os, re, shutil, sys, time, urllib.parse, datetime
from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
import markdown
import media

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE) + '/'
CONTENT = REPO + 'content/'
OUT = REPO + 'dist/'
VER = time.strftime('%m%d%H%M')
media.SRC, media.OUT, media.SITE = REPO, OUT + 'assets/media/', OUT

def load(path, default=None):
    try: return json.load(open(CONTENT + path, encoding='utf-8'))
    except FileNotFoundError: return default
def load_dir(folder):
    """Every JSON entry of a content folder, with its file name (without .json) as `slug`."""
    out = []
    d = CONTENT + folder
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith('.json'): continue
        try: e = json.load(open(os.path.join(d, f), encoding='utf-8'))
        except Exception as ex: print(f'!! 無法讀取 {folder}/{f}: {ex}'); continue
        e['slug'] = f[:-5]
        out.append(e)
    return out
def num(v, default=0):
    try: return float(v)
    except (TypeError, ValueError): return default

SITE = load('site.json', {})
SITE['tel_href'] = None
SITE['map_url'] = 'https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(SITE.get('address', ''))
ABOUT = load('about.json', {})

TYPES = [
    dict(key='floor-wall', name='地壁兩用磚', en='FLOOR & WALL'),
    dict(key='floor', name='地磚', en='FLOOR'),
    dict(key='exterior', name='外牆磚', en='EXTERIOR WALL'),
    dict(key='stair', name='樓梯磚', en='STAIR'),
    dict(key='hexagon', name='六角磚', en='HEXAGON'),
]

RAW_SERIES = load_dir('series')
RAW_PRODUCTS = load_dir('products')
RAW = dict(news=load_dir('news'), knowledge=load_dir('knowledge'), works=load_dir('works'), catalogs=load_dir('catalogs'))
DEALER_DATA = load('dealers.json', {}).get('dealers', [])
P = {i + 1: dict(p, id=i + 1) for i, p in enumerate(RAW_PRODUCTS)}

# ---------------------------------------------------------------- media
def norm_src(u):
    if not u or not isinstance(u, str): return None
    u = u.strip()
    if u.startswith(('http', 'data:', '//')): return None
    return urllib.parse.unquote(u.lstrip('/'))

def collect_media():
    """Every /media/... path mentioned anywhere in the content files (fields and article text)."""
    urls = set()
    def walk(o):
        if isinstance(o, dict):
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
        elif isinstance(o, str):
            if o.startswith('/media/') and '\n' not in o: urls.add(norm_src(o))
            else:
                for x in re.findall(r'\(<?(/media/[^)\s>"]+)', o) + re.findall(r'(?:src|href)="(/media/[^"]+)"', o): urls.add(norm_src(x))
    for o in (SITE, ABOUT, RAW_SERIES, RAW_PRODUCTS, RAW, DEALER_DATA): walk(o)
    return urls

M = media.build(collect_media())
def mm(u):
    m = M.get(norm_src(u) or '')
    return m if m and 'full' in m else None

def md_html(text):
    """Article text is written in Markdown in the admin; turn it into HTML."""
    return markdown.markdown(text or '', extensions=['tables', 'nl2br', 'sane_lists'])

# ---------------------------------------------------------------- helpers
def parse_size(text):
    m = re.search(r'(\d{2,4})\s*[xX×]\s*(\d{2,4})(?:\s*[xX×]\s*([\d.]+))?', text or '')
    if not m: return None
    a, b = int(m.group(1)), int(m.group(2))
    big, small = max(a, b), min(a, b)
    return dict(key=f'{big}x{small}', label=f'{big}×{small} mm', area=big * small, thick=m.group(3))

SPACE_FIX = {'室內地面': '室內地板', '室外地面': '室外地板'}
def clean_spaces(vals):
    out = []
    for v in vals or []:
        for x in re.split(r'[、,，]', v):
            x = SPACE_FIX.get(x.strip(), x.strip())
            if x and x not in out: out.append(x)
    return out

def split_vals(vals):
    out = []
    for v in vals or []:
        for x in re.split(r'[、,，]', v):
            x = x.strip()
            if x and x not in out: out.append(x)
    return out

def spec_pairs(p):
    pairs, notes = [], []
    if p.get('no'): pairs.append(('型號', p['no']))
    for line in p.get('spec', []):
        line = line.strip()
        if line.startswith('※'):
            notes.append(line); continue
        m = re.match(r'^([^：:]{1,8})[：:]\s*(.+)$', line)
        if m: pairs.append((m.group(1).strip(), m.group(2).strip())); continue
        if re.search(r'片\s*/\s*箱$', line): pairs.append(('裝箱', line))
        elif re.search(r'公斤\s*/\s*箱$', line): pairs.append(('箱重', line))
        elif re.search(r'片\s*/\s*坪$', line): pairs.append(('每坪', line))
        elif parse_size(line): pairs.append(('尺寸', line))
        else: notes.append(line)
    return pairs, notes

def tel_href(t):
    d = re.sub(r'\D', '', t or '')
    return '+886' + d[1:] if d.startswith('0') else d

def rich(html_src):
    """Clean editor HTML from the old site: local images, no fixed sizes, no font overrides."""
    if not html_src or not html_src.strip(): return ''
    s = BeautifulSoup(html_src, 'lxml')
    body = s.body or s
    for t in body.find_all(['script', 'style', 'iframe', 'object', 'embed']): t.decompose()
    for t in body.find_all(True):
        for a in list(t.attrs):
            if a.startswith('on') or a in ('id', 'class', 'dir', 'face', 'size', 'color', 'width', 'height', 'align'):
                del t[a]
        st = t.get('style')
        if st:
            keep = [x.strip() for x in st.split(';') if re.match(r'\s*(color|text-align|font-weight)\s*:', x)
                    and 'rgb(0, 0, 0)' not in x and '#000' not in x]
            if keep: t['style'] = '; '.join(keep)
            else: del t['style']
        if t.name == 'img':
            m = mm(t.get('src', ''))
            if not m: t.decompose(); continue
            t['src'] = 'ROOT/assets/media/' + m['full']
            t['width'], t['height'] = m['full_w'], m['full_h']
            t['loading'] = 'lazy'; t['alt'] = t.get('alt') or ''
        if t.name == 'a':
            h = t.get('href', '')
            lm = mm(h) if re.search(r'\.(jpe?g|png|gif)$', h, re.I) else None
            if lm: t['href'] = 'ROOT/assets/media/' + lm['full']; t['target'] = '_blank'
            elif h.startswith('http'): t['target'] = '_blank'; t['rel'] = 'noopener'
        if t.name == 'font': t.name = 'span'
    out = body.decode_contents().strip()
    out = re.sub(r'(<br\s*/?>\s*|&nbsp;\s*)+$', '', out).strip()
    if not BeautifulSoup(out, 'lxml').get_text(strip=True) and '<img' not in out: return ''
    return out

def caption_clean(c):
    c = (c or '').strip()
    if not c or not re.search(r'[\u4e00-\u9fff]', c): return ''   # camera file names etc.
    return c

SITE['tel_href'] = tel_href(SITE.get('tel', ''))

def slugify(s):
    s = re.sub(r'[^A-Za-z0-9]+', '-', s or '').strip('-')
    return s

# ---------------------------------------------------------------- products & series
used_slugs = set()
for pid, p in sorted(P.items()):
    p['name'] = (p.get('name') or p.get('no') or p['slug']).strip()
    base = slugify(p['slug']) or slugify(p.get('no') or p['name']) or f'p{pid}'
    slug = base if base.lower() not in used_slugs else f'{base}-{pid}'
    used_slugs.add(slug.lower())
    p['href'] = f'products/{slug}.html'
    p['scene_m'] = mm(p.get('scene'))
    p['sims_m'] = [dict(m=mm(x.get('image')), label=x.get('label') or '') for x in p.get('sims') or [] if isinstance(x, dict) and mm(x.get('image'))]
    p['scene_big'] = bool(p['scene_m'] and p['scene_m'].get('w', 0) >= 1200)
    brick = mm(p.get('brick'))
    p['cover_m'] = mm(p.get('cover'))
    p['face_m'] = brick or p['cover_m'] or p['scene_m']
    p['swatch_m'] = p['cover_m'] or p['face_m']
    p['spec'] = [x for x in (p.get('spec') or []) if isinstance(x, str)]
    p['spec_pairs'], p['spec_notes'] = spec_pairs(p)
    p['spaces'] = clean_spaces(p.get('spaces'))
    p['attr_list'] = [(k, v) for k, v in (('產品特性', split_vals(p.get('features'))), ('適用空間', p['spaces']), ('建議貼法', split_vals(p.get('laying')))) if v]
    sz = next((v for k, v in p['spec_pairs'] if k == '尺寸'), '')
    p['size_text'] = sz
    spec_all = ' | '.join(p['spec'])
    per_ping = re.search(r'([\d.]+)\s*片\s*/\s*坪', spec_all)
    per_box = re.search(r'(\d+)\s*片\s*/\s*箱', spec_all)
    kg_box = re.search(r'([\d.]+)\s*公斤', spec_all)
    p['calc'] = dict(ping=float(per_ping.group(1)) if per_ping else 0, box=int(per_box.group(1)), kg=float(kg_box.group(1)) if kg_box else 0) if per_box else None
    p['download_path'] = media.copy_original(norm_src(p.get('brick')), OUT) if p.get('brick') else None
    p['download_ext'] = os.path.splitext(p['download_path'])[1] if p['download_path'] else ''

BRANDS = []
for se in RAW_SERIES:
    bn = (se.get('brand') or '三和磁磚').strip()
    if bn not in [b['name'] for b in BRANDS]: BRANDS.append(dict(name=bn))
BRANDS.sort(key=lambda b: (b['name'] != '三和磁磚', b['name']))
for i, b in enumerate(BRANDS): b['id'] = i + 1
SERIES = []
for se in RAW_SERIES:
    prods = sorted((p for p in P.values() if str(p.get('series') or '') == se['slug']), key=lambda p: (num(p.get('order'), 999), p['name']))
    if not prods: continue
    tkey = se.get('type') if se.get('type') in [t['key'] for t in TYPES] else 'floor'
    t = next(x for x in TYPES if x['key'] == tkey)
    b = next(x for x in BRANDS if x['name'] == (se.get('brand') or '三和磁磚').strip())
    size_name = (se.get('size') or '').strip()
    name = re.sub(r'\s+', ' ', se.get('name') or se['slug']).strip()
    size = parse_size(size_name) or parse_size(name) or next((parse_size(p['size_text']) for p in prods if parse_size(p['size_text'])), None)
    spaces = []
    for p in prods:
        for x in p['spaces']:
            if x not in spaces: spaces.append(x)
    group = (se.get('category') or t['name']).strip()
    intro = rich(md_html(se.get('intro'))) if (se.get('intro') or '').strip() else ''
    s = dict(cid=se['slug'], order=num(se.get('order')), name=name, href=f"products/series-{slugify(se['slug']) or len(SERIES) + 1}.html", brand=b['id'], brand_name=b['name'],
             group=group, type_key=tkey, type_name=t['name'], type_en=t['en'],
             size_key=size['key'] if size else '', size_label=size['label'] if size else '',
             size_full=re.sub(r'\s+', '', size_name).replace('x', '×') if size_name else (size['label'] if size else ''),
             size_area=size['area'] if size else 0, spaces=spaces, products=prods,
             intro=Markup(intro) if intro else '',
             thumb=next((p['scene_m'] for p in prods if p['scene_big']), None) or next((p['face_m'] for p in prods if p['face_m']), None),
             has_scene=any(p['scene_big'] for p in prods))
    s['search'] = ' '.join([name, group, b['name']] + [p['name'] for p in prods]).lower()
    for p in prods: p['series_obj'] = s
    SERIES.append(s)
SERIES.sort(key=lambda s: -s['order'])
for t in TYPES:
    mine = [s for s in SERIES if s['type_key'] == t['key']]
    t['count'] = len(mine)
    t['thumb'] = next((s['thumb'] for s in mine if s['has_scene']), None) or next((s['thumb'] for s in mine if s['thumb']), None)
    if not t['thumb'] or t['thumb'].get('full_w', 0) < 700:
        cands = [x for s in mine for p in s['products'] for x in (p.get('face_m'), p.get('scene_m')) if x]
        if cands: t['thumb'] = max(cands, key=lambda x: x.get('full_w', 0))
TYPES_ON = [t for t in TYPES if t['count']]
sizes = {}
for s in SERIES:
    if s['size_key']: sizes[s['size_key']] = dict(key=s['size_key'], label=s['size_label'], area=s['size_area'])
SIZES = sorted(sizes.values(), key=lambda x: -x['area'])
SPACES = []
for want in ('室內地板', '室內牆壁', '室外地板', '室外牆壁', '陽台', '女兒牆'):
    if any(want in s['spaces'] for s in SERIES): SPACES.append(want)

# ---------------------------------------------------------------- other content
def articles(kind, folder):
    items = []
    for a in RAW[kind]:
        items.append(dict(id=a['slug'], title=a.get('title') or a['slug'], date=str(a.get('date') or '')[:10], href=f"{folder}/{slugify(a['slug']) or len(items) + 1}.html",
                          cover_m=mm(a.get('cover')), body=Markup(rich(md_html(a.get('body'))))))
    items.sort(key=lambda a: a['date'], reverse=True)
    return items
NEWS = articles('news', 'news')
KNOW = articles('knowledge', 'knowledge')

def cats_of(entries, order):
    names = []
    for e in entries:
        c = (e.get('category') or '其他').strip()
        if c not in names: names.append(c)
    names.sort(key=lambda n: order.get(n, 5))
    return [dict(cid=f'c{i + 1}', name=n) for i, n in enumerate(names)]

work_order = {'外牆磚': 0, '石英磚': 1, '活動照片': 9}
WORK_CATS, ALBUMS = cats_of(RAW['works'], work_order), []
for a in RAW['works']:
    cat = (a.get('category') or '其他').strip()
    photos = [dict(m=mm(ph.get('image')), caption_clean=caption_clean(ph.get('caption'))) for ph in a.get('photos') or [] if isinstance(ph, dict)]
    photos = [ph for ph in photos if ph['m']]
    ALBUMS.append(dict(id=a['slug'], order=num(a.get('order')), title=a.get('title') or a['slug'], cid=next(c['cid'] for c in WORK_CATS if c['name'] == cat), cat=cat,
                       href=f"works/{slugify(a['slug']) or len(ALBUMS) + 1}.html", cover_m=mm(a.get('cover')) or (photos[0]['m'] if photos else None), photos=photos))
ALBUMS.sort(key=lambda a: (work_order.get(a['cat'], 5), -a['order']))

CAT_CATS, CATALOGS = cats_of(RAW['catalogs'], {}), []
for a in RAW['catalogs']:
    cat = (a.get('category') or '其他').strip()
    pages = [m for m in (mm(x) for x in a.get('pages') or []) if m]
    CATALOGS.append(dict(id=a['slug'], title=a.get('title') or a['slug'], date=str(a.get('date') or '')[:7], cid=next(c['cid'] for c in CAT_CATS if c['name'] == cat), cat=cat,
                         href=f"catalogs/{slugify(a['slug']) or len(CATALOGS) + 1}.html", cover_m=mm(a.get('cover')) or (pages[0] if pages else None), pages_m=pages))
CATALOGS.sort(key=lambda a: (a['date'] or '0', int(a['id']) if str(a['id']).isdigit() else 0), reverse=True)

area_names = []
for d in DEALER_DATA:
    for g in d.get('areas') or []:
        if g not in area_names: area_names.append(g)
GROUPS = [dict(key=f'g{i}', label=g) for i, g in enumerate(area_names)]
gkey = {g: f'g{i}' for i, g in enumerate(area_names)}
DEALERS = []
for d in DEALER_DATA:
    DEALERS.append(dict(d, groups=d.get('areas') or [], tel_href=tel_href(d.get('tel')), group_keys=[gkey[g] for g in d.get('areas') or []],
                        map_url='https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(d.get('address') or '')))

HISTORY = []
hist = sorted(ABOUT.get('history') or [], key=lambda h: str(h.get('year')))
for label, test in (('2000 年至今', lambda y: y >= '2000'), ('1965 – 1999', lambda y: y < '2000')):
    items = [dict(year=str(h.get('year')), text=[x for x in str(h.get('text') or '').split('\n') if x.strip()]) for h in hist if test(str(h.get('year')))]
    if items: HISTORY.append(dict(label=label, items=items))
CERTS = [dict(title=c.get('title', ''), full_m=mm(c.get('image')), thumb_m=mm(c.get('image'))) for c in ABOUT.get('certs') or [] if mm(c.get('image'))]
COMPANY_PARAS = [x.strip() for x in re.split(r'\n\s*\n', ABOUT.get('text') or '') if x.strip()]
FACTS = [f for f in ABOUT.get('facts') or [] if f.get('big')]

HERO = [dict(m=mm(h.get('image')), alt='三和磁磚空間情境') for h in SITE.get('hero') or [] if mm(h.get('image'))]
PAGE_BANNERS = [dict(m=mm(u)) for u in SITE.get('page_banners') or [] if mm(u)] or list(HERO)
def banner_of(url_list, fallback=0):
    for u in url_list or []:
        m = mm(u)
        if m: return m
    return PAGE_BANNERS[fallback % len(PAGE_BANNERS)]['m'] if PAGE_BANNERS else None

NAV = [
    dict(key='products', label='產品總覽', href='products/index.html',
         sub=[dict(label=t['name'], href=f"products/index.html#type={t['key']}") for t in TYPES_ON]),
    dict(key='works', label='作品實照', href='works/index.html'),
    dict(key='catalogs', label='電子目錄', href='catalogs/index.html'),
    dict(key='knowledge', label='知識寶庫', href='knowledge/index.html'),
    dict(key='about', label='關於我們', href='about/index.html',
         sub=[dict(label='公司簡介', href='about/index.html'), dict(label='歷年大事紀', href='about/history.html'),
              dict(label='認證與證書', href='about/certificates.html'), dict(label='最新消息', href='news/index.html')]),
    dict(key='dealers', label='經銷據點', href='dealers/index.html'),
    dict(key='contact', label='聯絡我們', href='contact/index.html'),
]

# ---------------------------------------------------------------- render
env = Environment(loader=FileSystemLoader(os.path.join(HERE, 'templates')), autoescape=select_autoescape(['html']),
                  trim_blocks=True, lstrip_blocks=True)
def srcset(m, size, root):
    names = ('small', 'thumb') if size == 'thumb' else ('thumb', 'mid', 'full')
    seen, out = set(), []
    for n in names:
        if m.get(n) and m[n] not in seen:
            seen.add(m[n]); out.append(f"{root}assets/media/{m[n]} {m[n + '_w']}w")
    return ', '.join(out)
env.globals['srcset'] = srcset
PAGES = []
SITE_URL = (SITE.get('url') or '/').rstrip('/') + '/'
SITE_PATH = urllib.parse.urlparse(SITE_URL).path or '/'
PREVIEW = 'github.io' in SITE_URL or 'pages.dev' in SITE_URL    # a preview address: keep it out of search engines
def ld(obj):
    return Markup(json.dumps(obj, ensure_ascii=False).replace('</', '<\\/'))
ORG_LD = {'@context': 'https://schema.org', '@type': 'Organization', 'name': SITE.get('name'), 'legalName': SITE.get('company'), 'url': SITE_URL,
          'logo': SITE_URL + 'assets/brand/touch-icon.png', 'telephone': SITE.get('tel_href'), 'email': SITE.get('email'), 'foundingDate': '1965',
          'address': {'@type': 'PostalAddress', 'streetAddress': SITE.get('address'), 'postalCode': SITE.get('zip'), 'addressCountry': 'TW'}}
def render(path, tpl, **ctx):
    depth = path.count('/')
    root = '../' * depth
    if path == '404.html': root = SITE_PATH       # served for any missing address, so links must be absolute
    pretty = re.sub(r'(^|/)index\.html$', r'\1', path)
    base = dict(site=SITE, nav=NAV, types=TYPES_ON, root=root, ver=VER, year=datetime.date.today().year,
                title='', description='', body_class='', section='', og_image='', jsonld='', noindex=PREVIEW or path == '404.html',
                site_url=SITE_URL, canonical='' if path == '404.html' else SITE_URL + pretty,
                default_og='assets/media/' + HERO[0]['m']['mid'] if HERO else 'assets/brand/touch-icon.png')
    base.update(ctx)
    html = env.get_template(tpl).render(**base)
    html = html.replace('ROOT/', root)
    dst = OUT + path
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'w', encoding='utf-8').write(html)
    if path != '404.html': PAGES.append(path)

def product_ld(p, s):
    imgs = [SITE_URL + 'assets/media/' + m['full'] for m in (p['face_m'], p['scene_m']) if m]
    return ld({'@context': 'https://schema.org', '@type': 'Product', 'name': f"{s['name']} {p['name']}", 'sku': p.get('no') or p['name'],
               'brand': {'@type': 'Brand', 'name': s['brand_name']}, 'category': s['type_name'], 'image': imgs,
               'description': '、'.join([s['type_name'], p['size_text'] or s['size_full']] + [x for k, v in p['attr_list'] if k == '產品特性' for x in v]),
               'url': SITE_URL + p['href']})

def main():
    # remove stale pages from an earlier build (processed images are kept as a cache)
    for d, _, fs in os.walk(OUT):
        if d.startswith(OUT + 'assets'): continue
        for f in fs:
            if f.endswith('.html'): os.remove(os.path.join(d, f))
    featured, seen_t = [], {}
    for s in sorted(SERIES, key=lambda s: (not s['has_scene'], -s['order'])):
        if seen_t.get(s['type_key'], 0) < 3 and s['thumb']:
            featured.append(s); seen_t[s['type_key']] = seen_t.get(s['type_key'], 0) + 1
        if len(featured) == 8: break
    home_works = [a for a in ALBUMS if a['cat'] != '活動照片' and a['cover_m']][:5]
    render('index.html', 'home.html', body_class='is-home', section='home', jsonld=ld(ORG_LD), hero=HERO, facts=FACTS,
           featured=featured, series_count=len(SERIES), works=home_works, knowledge=KNOW, news=NEWS)

    model_index = json.dumps([dict(n=p['name'], s=p['series_obj']['name'], h=p['href'],
                                   t=(p['swatch_m'] or {}).get('small', '')) for p in P.values() if 'series_obj' in p],
                             ensure_ascii=False).replace('</', '<\\/')
    render('products/index.html', 'products.html', section='products', title='產品總覽',
           series=SERIES, sizes=SIZES, spaces=SPACES, brands=BRANDS, product_count=len(P),
           banner=banner_of(None, 5), model_index=Markup(model_index),
           description='三和磁磚全系列產品：地壁兩用磚、地磚、外牆磚、樓梯磚、六角磚，可依尺寸與適用空間篩選。')
    for s in SERIES:
        sib = [x for x in SERIES if x['type_key'] == s['type_key'] and x is not s]
        sib.sort(key=lambda x: (x['size_key'] != s['size_key'], -x['order']))
        render(s['href'], 'series.html', section='products', title=f"{s['name']}｜{s['type_name']}", s=s, siblings=sib[:4],
               description=f"{s['brand_name']} {s['name']} 系列，{s['size_full']}，共 {len(s['products'])} 款。", og_image='assets/media/' + s['thumb']['mid'] if s['thumb'] else '')
        for p in s['products']:
            others = [o for o in s['products'] if o is not p][:10]
            render(p['href'], 'product.html', section='products', title=f"{p['name']}｜{s['name']}", s=s, p=p, others=others,
                   description=f"{s['brand_name']} {s['name']} {p['name']}" + (f"，尺寸 {p['size_text']}" if p['size_text'] else '') + '。',
                   og_image='assets/media/' + (p['scene_m'] or p['face_m'])['mid'] if (p['scene_m'] or p['face_m']) else '',
                   jsonld=product_ld(p, s))

    render('works/index.html', 'works.html', section='works', title='作品實照',
           cats=WORK_CATS, albums=ALBUMS, banner=banner_of(None, 1))
    for a in ALBUMS:
        others = [o for o in ALBUMS if o['cid'] == a['cid'] and o is not a][:4]
        render(a['href'], 'album.html', section='works', title=f"{a['title']}｜作品實照", a=a, others=others)

    render('catalogs/index.html', 'catalogs.html', section='catalogs', title='電子目錄',
           cats=CAT_CATS, items=CATALOGS, banner=banner_of(None, 2))
    for a in CATALOGS:
        render(a['href'], 'catalog.html', section='catalogs', title=f"{a['title']}｜電子目錄", a=a)

    for kind, items, folder, en, zh, lead, oldp in (
            ('knowledge', KNOW, 'knowledge', 'KNOWLEDGE', '知識寶庫', '挑磚、貼磚前值得先知道的事。', 'knowledge.php'),
            ('news', NEWS, 'news', 'NEWS', '最新消息', '', 'news.php')):
        render(f'{folder}/index.html', 'articles.html', section='about' if kind == 'news' else kind, title=zh, items=items, en=en, zh=zh, lead=lead,
               banner=banner_of(None, 3))
        for i, a in enumerate(items):
            render(a['href'], 'article.html', section='about' if kind == 'news' else kind, title=a['title'], a=a, zh=zh,
                   list_href=f'{folder}/index.html', prev=items[i - 1] if i > 0 else None, next=items[i + 1] if i + 1 < len(items) else None)

    ab = banner_of(None, 6)
    render('about/index.html', 'about.html', section='about', title='公司簡介', page_title='公司簡介', sub='company', banner=ab,
           company_paras=COMPANY_PARAS, about_pic=mm(ABOUT.get('image')), about_heading=ABOUT.get('heading', ''), facts=FACTS)
    render('about/history.html', 'about.html', section='about', title='歷年大事紀', page_title='歷年大事紀', sub='history', banner=ab, history=HISTORY)
    render('about/certificates.html', 'about.html', section='about', title='認證與證書', page_title='認證與證書', sub='certs', banner=ab, certs=CERTS)
    render('dealers/index.html', 'dealers.html', section='dealers', title='經銷據點', dealers=DEALERS, groups=GROUPS, banner=banner_of(None, 4),
           description='三和磁磚全台經銷據點查詢，可依地區篩選並直接撥號或開啟地圖導航。')
    render('contact/index.html', 'contact.html', section='contact', title='聯絡我們', banner=banner_of(None, 1))
    render('404.html', '404.html', title='找不到頁面')

    os.makedirs(OUT + 'assets', exist_ok=True)
    for f in ('site.css', 'site.js'):
        shutil.copyfile(os.path.join(HERE, 'static', f), OUT + 'assets/' + f)
    if os.path.isdir(os.path.join(HERE, 'static', 'brand')):
        shutil.copytree(os.path.join(HERE, 'static', 'brand'), OUT + 'assets/brand', dirs_exist_ok=True)
    if os.path.isdir(REPO + 'admin'):
        shutil.copytree(REPO + 'admin', OUT + 'admin', dirs_exist_ok=True)
    # old site addresses -> new pages (used by functions/_middleware.js on Cloudflare Pages)
    if os.path.exists(os.path.join(HERE, 'old-redirects.json')):
        old = json.load(open(os.path.join(HERE, 'old-redirects.json'), encoding='utf-8'))
        json.dump({k: v for k, v in old.items() if v in PAGES or v == 'index.html'}, open(OUT + 'old-redirects.json', 'w'), ensure_ascii=False)
        json.dump(dict(version=1, include=['/*.php'], exclude=[]), open(OUT + '_routes.json', 'w'))
    today = datetime.date.today().isoformat()
    urls = ''.join(f"<url><loc>{SITE_URL}{urllib.parse.quote(re.sub(r'(^|/)index[.]html$', lambda m: m.group(1), p))}</loc><lastmod>{today}</lastmod></url>\n" for p in PAGES)
    open(OUT + 'sitemap.xml', 'w', encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n')
    open(OUT + 'robots.txt', 'w').write('User-agent: *\nDisallow: /\n' if PREVIEW else f'User-agent: *\nDisallow: /admin/\nSitemap: {SITE_URL}sitemap.xml\n')
    miss = [u for u, m in M.items() if not m or 'full' not in m]
    print(f'pages {len(PAGES)}  series {len(SERIES)}  products {len(P)}  media ok {len(M) - len(miss)} missing {len(miss)}')
    for u in miss[:15]: print('  missing', u, M[u])

if __name__ == '__main__':
    main()
