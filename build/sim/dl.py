import json,os,sys,urllib.request
def get(u,p):
    if os.path.exists(p) and os.path.getsize(p)>0: return
    os.makedirs(os.path.dirname(p),exist_ok=True)
    urllib.request.urlretrieve(u,p)
for a in sys.argv[1:]:
    f=json.load(urllib.request.urlopen(urllib.request.Request('https://api.polyhaven.com/files/'+a,headers={'User-Agent':'sim-builder'})))
    if 'gltf' in f:
        g=f['gltf'].get('2k') or f['gltf']['1k']; g=g['gltf']
        d=f'models/{a}/'; get(g['url'],d+a+'.gltf')
        for k,v in g.get('include',{}).items(): get(v['url'],d+k)
        print('model',a)
    else:
        h=f['hdri']['2k']['hdr']['url']; get(h,f'hdri/{a}.hdr'); print('hdri',a)
