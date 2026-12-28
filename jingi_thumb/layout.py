"""確定した見た目で組む。人物の大きさ、札の左右、小窓の場所を、顔の位置から計算で決める。お金はかからない"""
from look import *
EXT=90
COLS=[(206,10,24),(20,60,170),(86,30,150),(0,110,70)]
def inter(a,b): return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def fill(p,m,n=12):
    """人を小さく置く時、元の位置の人をまわりの色でなめらかに埋める"""
    a=np.asarray(p).astype(float); w=(np.asarray(dil(m,n))<40).astype(float); o=a.copy(); todo=w<.5
    for r in (6,12,24,48,96,190):
        B=lambda v:np.asarray(Image.fromarray(np.clip(v,0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(r))).astype(float)
        bw=B(w*255)/255; q=np.stack([B(a[...,c]*w) for c in range(3)],-1)/np.maximum(bw,1e-3)[...,None]; ok=todo&(bw>.12); o[ok]=np.clip(q[ok],0,255); todo&=~ok
    if todo.any(): o[todo]=a[w>.5].mean(0) if (w>.5).any() else 90
    z=Image.fromarray(((w<.5)*255).astype('uint8')).filter(ImageFilter.GaussianBlur(3)); r=p.copy(); r.paste(Image.fromarray(o.astype('uint8')).filter(ImageFilter.GaussianBlur(4)),(0,0),z); return r
def seen(o,k,tx,ty,*hide):
    """箱oのうち、画面の中にあって、字や札に隠れない割合"""
    b=(o[0]*k+tx,o[1]*k+ty,o[2]*k+tx,o[3]*k+ty); ar=max(1,(b[2]-b[0])*(b[3]-b[1])); return max(0,(inter(b,(0,0,W,H))-sum(inter(b,h) for h in hide))/ar)
def compose(photo,mask,face,mouth,big,plate_parts,date,i=1,n=1,inset=None,inset_src=None,note_t='',col=0,bgplate=None,obj=None,crop=.16,others=()):
    """photo/mask=1280x720, face=(x0,y0,x1,y1) と mouth=口の下端(y) は画素。mask=None なら切り抜かず、元の写真のまま組む(ふだんはこちら)。
    obj=言葉の物の箱(画素)。できるだけ字に隠れない置き方を選ぶ。crop=頭の上を切ってよい割合。others=ほかの人の顔の箱。画面の外か字の下に出せない置き方は使わない"""
    g=bigline(big); f=lambda h:sum(F(SANS,h*.70).getlength(s) for s,_ in plate_parts)+h*.74+12; h=PH
    while f(h)>W-60 and h>PMIN: h-=2
    ytext=g['top']-14; yplate=g['top']-GAP-10-h-8
    fh,fw=face[3]-face[1],face[2]-face[0]; M=None if mask is None else np.asarray(mask)>128
    touch=(False,)*3 if M is None else (bool(M[:,2].any()),bool(M[:,-10].any()),bool(M[-3].any()))    # 左、右、下の端に体が触れているか
    pw=f(h); xs=[X0,int(W-pw-120),int((W-pw)/2)]+list(range(60,int(W-pw-24),40)); pb=lambda x:(x-8,g['top']-GAP-10-h,x+pw,g['top']-GAP)
    best=None
    for k in [x/100 for x in range(80,176,3)]:
        if M is None and k<1: continue                          # 切り抜きが無い時は、写真ごと小さくはできない
        for ty in range(-260,41,8):
            ft,fb,mb=face[1]*k+ty,face[3]*k+ty,mouth*k+ty
            if mb>ytext or ft<-22*k-(crop*fh*k if M is None else 0) or (k<1 and ty>0) or (k>=1 and not(ty<=0 and 720*k+ty>=720-(EXT if M is None else 0))): continue
            lo,hi=(int(min(0,W-W*k)),0) if k>=1 else (0,0 if touch[0] else int(W-W*k))
            for tx in range(lo,hi+1,24) if hi>lo else [lo]:
                a=(face[0]*k+tx,ft,face[2]*k+tx,fb)
                if a[0]<-5 or a[2]>W-5: continue
                sc=-abs(fh*k-430)*1.1 - inter(a,(0,0,200,232 if n>1 else 125))/60 - max(0,fb-ytext)*.8 - abs((a[0]+a[2])/2-(400 if inset or a[0]<640 else 640))*.25 - abs(k-1)*60 - max(0,-22*k-ft)*1.2 - max(0,720-720*k-ty)*1.2
                if obj: sc-=(1-seen(obj,k,tx,ty,(0,g['top'],g['right'],H)))*260
                if best is not None and sc<=best[0]: continue
                if any(seen(b,k,tx,ty,(0,g['top'],g['right'],H))>.12 for b in others): continue
                mz=(a[0]+fw*k*.2,ft,a[2]-fw*k*.2,mb)              # 札が口にかからない置き場所があるか
                if any(inter(pb(x),mz)==0 for x in xs): best=(sc,k,tx,ty,a,mb)
    if best is None: return None,'顔を文字の上に置けないか、ほかの人の顔が残る'
    _,k,tx,ty,a,mb=best
    if k>=1:
        q=(bgplate or photo).resize((round(W*k),round(H*k)),Image.LANCZOS); o=Image.new('RGB',(q.width,q.height+EXT)); o.paste(q,(0,0)); o.paste(q.crop((0,q.height-EXT,q.width,q.height)).transpose(Image.FLIP_TOP_BOTTOM),(0,q.height))
        im=o.crop((-tx,-ty,-tx+W,-ty+H))                        # 顔が大きい時は写真を上へずらし、字の下に隠れる端を折り返しで足す
    else: im=(bgplate or (photo if M is None else fill(photo,mask))).copy()
    br=1.10 if np.asarray(im.convert('L')).mean()<95 else 1.0; im=ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(br)).enhance(1.06)
    if M is not None:
        fx=lambda q:(q.paste(q.crop((0,711,W,712)).resize((W,8)),(0,712)),q)[1]; p,m=fx(photo.copy()),fx(mask.copy()).filter(ImageFilter.MinFilter(3))
        ext=lambda q:(lambda o:(o.paste(q,(0,0)),o.paste(q.transpose(Image.FLIP_TOP_BOTTOM).crop((0,0,W,300)),(0,H)),o)[2])(Image.new(q.mode,(W,H+300)))
        P,Q=ext(p),ext(m); sz=(round(W*k),round((H+300)*k)); P,Q=P.resize(sz,Image.LANCZOS),Q.resize(sz,Image.LANCZOS)
        P=ImageEnhance.Color(ImageEnhance.Brightness(P).enhance(br)).enhance(1.06)        # 白いぼかしは付けない(12/28 本人「なしで決める」)
        im.paste(P,(tx,ty),Q)
    floor(im,470,.5); boxes=[]
    if inset:
        s=inset_src or photo; ar=(inset[2]-inset[0])/(inset[3]-inset[1]); best=None
        for hh in range(410,149,-10):
            w=hh*ar
            if w>470: continue
            for y in (12,30,60):
                b=(1258-w-20,y,1258,y+hh+30)
                if b[3]+(56 if note_t else 0)<ytext-4 and inter(b,a)==0: best=best or (hh,b)
        if best: hh,b=best; wipe(im,s,tuple(map(int,inset)),int(b[0]),int(b[1]),hh,rot=-3); boxes.append(b)
    x=min(xs,key=lambda x:(inter(pb(x),(a[0]+fw*k*.2,a[1],a[2]-fw*k*.2,mb))>0,inter(pb(x),(a[0],a[1],a[2],mb+12))+sum(inter(pb(x),b) for b in boxes),xs.index(x))); r=words(im,plate_parts,COLS[col],big,int(x))
    if inter(pb(x),(a[0]+fw*k*.2,a[1],a[2]-fw*k*.2,mb))>0: return None,'札が口にかかる'
    if note_t and boxes: b=boxes[0]; f2=ImageFont.truetype(KEI,46); note(im,note_t,int(min(W-f2.getlength(note_t)-24,(b[0]+b[2])/2-f2.getlength(note_t)/2)),int(b[3]-6),46)
    tag(im,date); part(im,i,n); vis=None if not obj else round(seen(obj,k,tx,ty,(0,g['top'],g['right'],H),pb(x),(0,0,200,232 if n>1 else 125),*boxes),2)
    return im,dict(物が見える割合=vis,小窓=bool(boxes),倍率=k,ずらし=(tx,ty),顔=tuple(map(round,a)),口=round(mb),**r)
