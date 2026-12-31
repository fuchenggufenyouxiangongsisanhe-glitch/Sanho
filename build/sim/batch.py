import sys; sys.path.insert(0,'/tmp/bpylib'); sys.path.insert(0,'/tmp/sim')
import json,glob,os,re,numpy as np,tex,compose
R='/tmp/repo/'; LAB=dict(living='客廳',bath='浴室',terrace='戶外露台',facade='建築外牆')
S={f.split('/')[-1][:-5]:json.load(open(f)) for f in glob.glob(R+'content/series/*.json')}
def size_of(p,se):
    for src in [x for x in p.get('spec') or [] if x.startswith('尺寸')]+[se.get('size') or '',(se.get('name') or '') if 'mm' in (se.get('name') or '') else '']:
        if tex.dims(src): return src
    if '澄品' in (se.get('name') or ''): return '195x45'
    return {'exterior':'227x60','hexagon':'198x172'}.get(se.get('type'),'600x300')
def scenes_for(p,se):
    t=se.get('type'); sp=p.get('spaces') or []
    if t=='exterior': return ['facade']
    if t=='floor': return ['terrace','living']
    if t=='hexagon': return ['living','bath']
    if t=='stair': return [] if any(k in se['name'] for k in ('止滑條','雙圖紋')) else ['terrace']
    return ['living','bath']+(['terrace'] if '室外地板' in sp else [])
FULLH={37:.9,90:.9,38:.9,116:.9,113:.9,114:.9,51:.9,53:1.2,123:.9,118:1.8,54:.9,80:.75,79:.75,93:.9,94:.9,92:.9,89:.6,97:1.2,103:1.2,124:1.2,85:.6,98:1.2,99:1.8}
CROP={54:(0,0,0,.34),80:(0,0,.13,0),79:(0,0,.13,0)}
def texture(p,se):
    src=p.get('brick') or p.get('cover')
    if not src or not os.path.exists(R+src.lstrip('/')): return None
    if se.get('type')=='hexagon': return tex.hexpatch(src,size_of(p,se))
    sid=int(p['series']); return tex.patch(src,size_of(p,se),se.get('type'),FULLH.get(sid),CROP.get(sid),label=sid in (7,12))
def slug(n): return re.sub(r'[^0-9A-Za-z\-]+','-',n).strip('-') or 'x'
ONLY=[x for x in os.environ.get('ONLY','').split(',') if x]
def run(files, write=True, only=None):
    os.makedirs(R+'media/sim',exist_ok=True); log=[]
    for f in files:
        p=json.load(open(f)); se=S[str(p['series'])]; sc=scenes_for(p,se)
        if only: sc=[s for s in sc if s in only]
        if not sc: continue
        t=texture(p,se)
        if t is None: print('no texture',p['name']); continue
        P,mw,mh,mir=t; sims=[]
        for s in sc:
            pid=os.path.basename(f)[:-5]; out=f'media/sim/{pid}-{slug(p["name"])}-{s}.jpg'
            if (not ONLY or s in ONLY) or not os.path.exists(R+out): compose.compose(s,P,mw,mh,mir,R+out,wall_plain=(se.get('type')=='hexagon'))
            sims.append(dict(image='/'+out,label=LAB[s]))
        log.append((p['name'],se['name'],size_of(p,se),round(mw,2),round(mh,2)))
        if write:
            p['sims']=sims; json.dump(p,open(f,'w'),ensure_ascii=False,indent=2)
    return log
if __name__=='__main__':
    fs=sorted(glob.glob(R+'content/products/*.json'))
    if sys.argv[1]=='sample':   # first product of each series, no json writes
        seen=set(); pick=[]
        for f in fs:
            p=json.load(open(f))
            if p['series'] not in seen: seen.add(p['series']); pick.append(f)
        for l in run(pick,write=False): print(*l)
    else:
        k,n=int(sys.argv[2]),int(sys.argv[3])
        for l in run(fs[k::n]): print(*l)
