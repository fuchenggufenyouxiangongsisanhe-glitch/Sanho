"""Image pipeline: images uploaded to /media -> optimised site assets (large + thumbnail)."""
import hashlib, os, sys, json, shutil
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageOps
SRC = ''    # set by gen.py: repository root
OUT = ''    # set by gen.py: dist/assets/media/
SITE = ''   # set by gen.py: dist/
# name, longest side in px, WebP quality
VARIANTS = (('small', 400, 76), ('thumb', 720, 78), ('mid', 1200, 80), ('full', 1800, 82))

def key(u):
    return hashlib.md5(u.encode('utf-8')).hexdigest()[:14]

def one(job):
    u, SRC, OUT = job
    src = SRC + u
    if not os.path.isfile(src):
        return u, None
    k = key(u)
    meta_p = OUT + 'meta/' + k + '.v2.json'
    if os.path.exists(meta_p):
        return u, json.load(open(meta_p))
    try:
        im = Image.open(src)
        im = ImageOps.exif_transpose(im)
        # every content image is a photo or a tile picture: flatten transparency onto white
        if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info):
            im = im.convert('RGBA')
            bg = Image.new('RGB', im.size, (255, 255, 255))
            bg.paste(im, mask=im.getchannel('A'))
            im = bg
        else:
            im = im.convert('RGB')
        w, h = im.size
        out = {'w': w, 'h': h}
        prev = None
        for name, mx, q in VARIANTS:
            c = im.copy()
            c.thumbnail((mx, mx), Image.LANCZOS)
            if prev and c.size == prev[1]:        # source is no bigger than the previous size: reuse that file
                out[name] = prev[0]
            else:
                out[name] = f'{name}/{k}.webp'
                c.save(OUT + out[name], 'WEBP', quality=q, method=5)
            out[name + '_w'], out[name + '_h'] = c.size
            prev = (out[name], c.size)
        json.dump(out, open(meta_p, 'w'))
        return u, out
    except Exception as e:
        return u, {'error': str(e)[:100]}

def build(urls):
    for d in ('small', 'thumb', 'mid', 'full', 'meta'):
        os.makedirs(OUT + d, exist_ok=True)
    res = {}
    with ProcessPoolExecutor(4) as ex:
        for u, m in ex.map(one, [(u, SRC, OUT) for u in sorted(set(urls))], chunksize=8):
            res[u] = m
    return res

def copy_original(u, dest_dir):
    """Copy a downloadable original (single tile image) unchanged. Returns site-relative path or None."""
    src = SRC + u
    if not os.path.isfile(src):
        return None
    ext = os.path.splitext(u)[1].lower() or '.jpg'
    convert = ext not in ('.jpg', '.jpeg', '.png')   # e.g. WebP saved by the admin: offer a JPG download instead
    if convert: ext = '.jpg'
    p = f'assets/downloads/{key(u)}{ext}'
    dst = SITE + p
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst):
        if convert:
            try: Image.open(src).convert('RGB').save(dst, quality=92)
            except Exception: return None
        else:
            shutil.copyfile(src, dst)
    return p
