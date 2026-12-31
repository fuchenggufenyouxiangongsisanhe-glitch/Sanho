import sys; sys.path.insert(0,'/tmp/bpylib'); sys.path.insert(0,'/tmp/sim')
import OpenEXR, numpy as np, cv2, tex
_cache={}
def exr(p):
    f=OpenEXR.File(p); d={}
    for part in f.parts:
        for k,ch in part.channels.items(): d[k.split('.',1)[1] if k.startswith('ViewLayer.') else k]=np.asarray(ch.pixels,dtype=np.float32)
    return d
def scene(name):
    if name in _cache: return _cache[name]
    a=exr(f'/tmp/sim/out/{name}_A.exr'); b=exr(f'/tmp/sim/out/{name}_B.exr')
    def get(d,key):
        for k in d:
            if k.startswith(key): return d[k]
        raise KeyError(key+' '+str(list(d)))
    A=get(a,'Combined')[...,:3]; B=get(b,'Combined')[...,:3]; pos=np.dstack([a['Position.'+c] for c in 'XYZ']); nor=np.dstack([a['Normal.'+c] for c in 'XYZ']); idx=np.rint(a['Object Index.X']).astype(int)
    if idx.ndim==3: idx=idx[...,0]
    L=np.clip(B-A,0,None)/0.8
    n=np.abs(nor); floor=n[...,2]>0.7; xw=(n[...,0]>n[...,1])&~floor
    u=np.where(floor,pos[...,0],np.where(xw,pos[...,1],pos[...,0])); v=np.where(floor,pos[...,1],pos[...,2])
    _cache[name]=(A,L,u.astype(np.float32),v.astype(np.float32),idx); return _cache[name]
def tone(x, exposure=1.0):
    x=x*exposure
    a,b,c,d,e=2.51,0.03,2.43,0.59,0.14   # ACES-like curve
    y=np.clip((x*(a*x+b))/(x*(c*x+d)+e),0,1)
    return np.where(y<=0.0031308,y*12.92,1.055*y**(1/2.4)-0.055)
EXPO=dict(living=0.95,bath=0.55,terrace=0.5,facade=0.36)
def compose(name, P, mw, mh, mirror, out, size=(1280,800), q=84, wall_plain=False):
    A,L,u,v,idx=scene(name); pyr=tex.pyramid(P,mirror)
    col=tex.sample(pyr,u,v,mw,mh,mirror); avg=pyr[-1].reshape(-1,3).mean(axis=0)
    tile=(idx>0)[...,None]; c=np.where(tile,col,avg[None,None,:])
    if wall_plain: c=np.where((idx==2)[...,None],np.float32(0.78),c)
    lin=A+L*c; mx=np.maximum(lin[...,0],lin[...,2]); gm=((lin[...,1]>1.25*mx)&(idx==0))[...,None]
    lum=lin.mean(axis=2,keepdims=True); lin=np.where(gm,(0.55*lin+0.45*lum)*0.7,lin)
    img=tone(lin,EXPO[name]); img=(np.clip(img,0,1)*255+0.5).astype(np.uint8)[...,::-1]
    img=cv2.resize(img,size,interpolation=cv2.INTER_AREA); cv2.imwrite(out,img,[cv2.IMWRITE_JPEG_QUALITY,q])
