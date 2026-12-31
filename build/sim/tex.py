import sys; sys.path.insert(0,'/tmp/bpylib')
import numpy as np, cv2, re, json, math
REPO='/tmp/repo'
def dims(size):
    m=re.findall(r'(\d+(?:\.\d+)?)',(size or '').replace('X','x'))
    if len(m)<2: return None
    a,b=float(m[0])/1000,float(m[1])/1000
    return (max(a,b),min(a,b))
def trim(im):
    h,w=im.shape[:2]; g=im.astype(np.float32)
    white=(g.min(axis=2)>246)
    x0,x1,y0,y1=0,w,0,h
    for _ in range(4):
        sub=white[y0:y1,x0:x1]
        cols=sub.mean(axis=0); xs=np.where(cols<0.9)[0]
        if len(xs)==0: return im
        x0,x1=x0+xs[0],x0+xs[-1]+1
        sub=white[y0:y1,x0:x1]; rows=sub.mean(axis=1); ys=np.where(rows<0.9)[0]
        if len(ys)==0: return im
        y0,y1=y0+ys[0],y0+ys[-1]+1
    # ragged edges: trim columns with >3% white
    sub=white[y0:y1,x0:x1]; cols=sub.mean(axis=0)
    xs=np.where(cols<0.03)[0]
    if len(xs)>0.5*(x1-x0): x0,x1=x0+xs[0],x0+xs[-1]+1
    # smeared (stretched) borders: identical neighbouring columns
    gray=g[y0:y1,x0:x1].mean(axis=2); d=np.abs(np.diff(gray,axis=1)).mean(axis=0)
    a=0
    while a<len(d)-1 and d[a]<0.6: a+=1
    b=len(d)
    while b>1 and d[b-1]<0.6: b-=1
    if a>=6: x0+=a+1
    if len(d)-b>=6: x1-=(len(d)-b)+1
    out=im[y0:y1,x0:x1]
    return out if out.shape[0]*out.shape[1]>0.25*h*w else im
def degrout(t):
    """pure-white joints in sample boards -> neutral grout colour"""
    wm=(t.min(axis=2)>246); fr=wm.mean()
    if fr<0.0003 or fr>0.25: return t
    med=np.median(t[~wm].reshape(-1,3),axis=0)
    if med.mean()>215: return t
    t=t.copy(); g=0.55*med+0.45*np.array([205,205,205]); wm2=cv2.dilate(wm.astype(np.uint8),np.ones((3,3),np.uint8))>0
    t[wm2]=g.astype(np.uint8); return t
def lines(gray,axis):
    g=cv2.GaussianBlur(gray,(0,0),1.0)
    if axis==0: e=np.abs(g[4:,:]-g[:-4,:]).mean(axis=1)
    else: e=np.abs(g[:,4:]-g[:,:-4]).mean(axis=0)
    return e
def has_lines(e,n):
    if n<=1: return True
    L=len(e); med=np.median(e)+0.3
    for k in range(1,n):
        p=int(L*k/n); r=max(3,int(L*0.012)); pk=e[max(0,p-r):p+r].max()
        side=np.concatenate([e[max(0,p-6*r):max(0,p-2*r)],e[p+2*r:p+6*r]])
        if pk<3.0*med or (len(side) and pk<2.5*np.percentile(side,90)): return False
    return True
def grid(t,c,r,w_m):
    """draw thin joints on tile boundaries of a c x r board (physical width w_m)"""
    H,W=t.shape[:2]; px=max(1,int(round(0.0025*W/w_m))); med=np.median(t.reshape(-1,3),axis=0)
    g=(med*0.72+25).astype(np.uint8); t=t.copy()
    for k in range(0,c+1):
        x=int(round(W*k/c)); t[:,max(0,x-px//2-(px%2)):min(W,x+px//2+1)]=g
    for k in range(0,r+1):
        y=int(round(H*k/r)); t[max(0,y-px//2-(px%2)):min(H,y+px//2+1),:]=g
    return t
def patch(brick_path, size, typ, full_h=None, crop=None, label=False):
    """returns (linear float patch tileable, metres_w, metres_h)"""
    im=cv2.imread(REPO+brick_path,cv2.IMREAD_COLOR)
    if im is None: return None
    d=dims(size)
    if not d: return None
    w,h=d; H0,W0=im.shape[:2]
    if typ=='exterior':
        a0=W0/H0
        if abs(a0-w/h)/(w/h)<0.15 or H0<W0/3.5:   # single tile image -> lay a running bond
            t=trim(im); t=cv2.resize(t,(int(round(w*1600)),int(round(h*1600))),interpolation=cv2.INTER_AREA)
            gr=int(0.006*1600); th,tw=t.shape[:2]; rows=6
            P=np.full((rows*(th+gr),2*(tw+gr),3),(150,152,154),np.uint8)
            rng=np.random.default_rng(3)
            for r in range(rows):
                off=(tw+gr)//2 if r%2 else 0
                for c in range(-1,3):
                    tt=t[:, ::-1] if rng.random()<0.5 else t
                    tt=np.clip(tt.astype(np.float32)*(0.96+0.08*rng.random()),0,255).astype(np.uint8)
                    x=c*(tw+gr)+off; xa,xb=max(0,x),min(P.shape[1],x+tw)
                    if xb>xa: P[r*(th+gr):r*(th+gr)+th, xa:xb]=tt[:,xa-x:xb-x]
            return lin(P), 2*(w+0.006), rows*(h+0.006), False
        ppm=H0/(6*(h+0.006)); t=degrout(trim(im)); pr=(h+0.006)*ppm; pc=(w+0.006)*ppm
        nr=int((t.shape[0]+pr*0.15)//(2*pr))*2; nc=int((t.shape[1]+pc*0.05)//pc)
        if nr>=2 and nc>=1:
            t=cv2.resize(t[:min(t.shape[0],int(round(nr*pr))), :min(t.shape[1],int(round(nc*pc)))],(int(round(nc*pc)),int(round(nr*pr))),interpolation=cv2.INTER_AREA)
            return lin(t), nc*(w+0.006), nr*(h+0.006), False
        return lin(t), t.shape[1]/ppm, t.shape[0]/ppm, True
    if label or (H0>200 and im[:int(H0*.1),:int(W0*.3)].min()<90 and np.median(im)>180):   # small printed label on a plain light tile
        im=im.copy(); im[:int(H0*.12),:int(W0*.32)]=np.median(im[int(H0*.3):,:].reshape(-1,3),axis=0).astype(np.uint8)
    if crop:
        l,tp,r,b=crop; im=im[int(H0*tp):int(H0*(1-b)), int(W0*l):int(W0*(1-r))]
    t=degrout(trim(im)); Ht,Wt=t.shape[:2]; a=Wt/Ht; gray=t.astype(np.float32).mean(axis=2)
    if full_h and abs(W0/H0-2.0)<0.12:
        ppm=H0/full_h; return lin(t), Wt/ppm, Ht/ppm, True
    er,ec=lines(gray,0),lines(gray,1)
    rdet=0
    for r in range(8,1,-1):
        if has_lines(er,r): rdet=r; break
    if rdet:
        c=a*rdet*h/w
        if c>=0.9 or abs(w-h)<0.01: return lin(t), c*w, rdet*h, not (abs(c-round(c))<0.06*c and has_lines(ec,round(c)))
        return lin(t), a*rdet*w, rdet*w, True
    cands=[]
    for (tw,th) in ((w,h),(h,w)):
        for r in range(1,5):
            c=a*r*th/tw; ci=round(c)
            if 1<=ci<=10 and abs(c-ci)/c<0.07: cands.append((r*ci, tw<th, r, ci, tw, th))
    if cands:
        _,_,r,ci,tw,th=min(cands)
        return lin(grid(t,ci,r,ci*tw)), ci*tw, r*th, False
    return lin(t), a*2*h, 2*h, True
def lin(im):
    x=im[...,::-1].astype(np.float32)/255
    return np.where(x<=0.04045,x/12.92,((x+0.055)/1.055)**2.4).astype(np.float32)
def hexpatch(brick_path,size):
    im=cv2.imread(REPO+brick_path,cv2.IMREAD_COLOR); 
    if im is None: return None
    px=im.reshape(-1,3).astype(np.float32); lum=px.mean(axis=1)
    bg_dark = np.median(lum[:im.shape[1]*3])<80   # top rows
    sel=px[lum>110] if bg_dark else px[lum<238]
    if len(sel)<100: sel=px
    col=np.median(sel,axis=0); d=dims(size) or (0.26,0.3)
    s=max(d)/2 if max(d)<0.5 else 0.13     # hexagon circumradius (m)
    ppm=1400; R=s*ppm; wv=math.sqrt(3)*R; Wp=int(round(wv*2)); Hp=int(round(3*R*2))
    P=np.zeros((Hp,Wp,3),np.float32); P[:]=col
    rng=np.random.default_rng(5); grout=np.array([60,62,64],np.float32) if col.mean()>150 else np.array([200,200,198],np.float32)
    yy,xx=np.mgrid[0:Hp,0:Wp].astype(np.float32)
    best=np.full((Hp,Wp),1e9,np.float32); second=np.full((Hp,Wp),1e9,np.float32); shade=np.ones((Hp,Wp),np.float32)
    cs=[]
    for j in range(-1,6):
        for i in range(-1,4):
            cs.append((i*wv+(wv/2 if j%2 else 0), j*1.5*R))
    for k,(cx,cy) in enumerate(cs):
        dd=np.hypot(xx-cx,yy-cy); f=0.95+0.1*((k*7919)%13)/13
        upd=dd<best; second=np.where(upd,best,np.minimum(second,dd)); shade=np.where(upd,f,shade); best=np.where(upd,dd,best)
    edge=(second-best)<0.004*ppm
    # periodic shade: recompute shade modulo so the patch tiles
    P=P*shade[...,None]; P[edge]=grout
    noise=cv2.GaussianBlur(rng.normal(0,6,(Hp,Wp)).astype(np.float32),(0,0),3); P=np.clip(P+noise[...,None],0,255).astype(np.uint8)
    return lin(P), Wp/ppm, Hp/ppm, False
def pyramid(P, mirror):
    if mirror:
        P=np.vstack([np.hstack([P,P[:,::-1]]),np.hstack([P[::-1],P[::-1,::-1]])])
    pyr=[P]
    while min(pyr[-1].shape[:2])>4: pyr.append(cv2.resize(pyr[-1],(max(1,pyr[-1].shape[1]//2),max(1,pyr[-1].shape[0]//2)),interpolation=cv2.INTER_AREA))
    return pyr
def sample(pyr, u, v, mw, mh, mirror):
    """u,v metres; patch physical size mw x mh. returns colours"""
    P=pyr[0]; H,W=P.shape[:2]; pw,ph=(mw*2,mh*2) if mirror else (mw,mh)
    x=(u/pw)%1.0*W; y=(v/ph)%1.0*H
    ux=np.gradient(x,axis=1); uy=np.gradient(x,axis=0); vx=np.gradient(y,axis=1); vy=np.gradient(y,axis=0)
    for g in (ux,uy): g[np.abs(g)>W/2]=0
    for g in (vx,vy): g[np.abs(g)>H/2]=0
    fp=np.maximum(np.hypot(ux,vx),np.hypot(uy,vy)); lod=np.clip(np.log2(np.maximum(fp,1e-3))+0.3,0,len(pyr)-1.001)
    out=np.zeros(u.shape+(3,),np.float32); l0=np.floor(lod).astype(int); fr=(lod-l0)[...,None]
    for L in range(int(l0.max())+2):
        if L>=len(pyr): break
        m0=(l0==L); m1=(l0==L-1)
        if not (m0.any() or m1.any()): continue
        s=2.0**L; img=pyr[L]
        smp=cv2.remap(img,(x/s-0.5).astype(np.float32),(y/s-0.5).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
        out+=smp*(np.where(m0[...,None],1-fr,0)+np.where(m1[...,None],fr,0))
    return out
