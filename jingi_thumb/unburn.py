"""焼き込まれた流れるコメントを、コマから消す。
字がどこを流れるかは、焼いた時と同じ計算 (scripts/strip_render.py) で分かる。字の下の絵は、すぐ前後 (0.75秒以内) の、字が乗っていないコマの同じ場所から持ってくる。
絵を想像で描き足すことはしない。前後のどのコマでも隠れている所だけ、すぐ周りの色でなだらかに埋める"""
import json,subprocess
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
import strip_render as R, emotes
FPS=60; HALF=45                                                   # 前後45コマ(0.75秒)まで見る
def blur(g,r):
    """一辺 2r+1 の平均"""
    for ax in (0,1):
        q=np.cumsum(np.pad(g,[(r+1,r) if k==ax else (0,0) for k in (0,1)]).astype(np.float64),ax); n=q.shape[ax]; g=(np.take(q,range(2*r+1,n),ax)-np.take(q,range(0,n-2*r-1),ax))/(2*r+1)
    return g
def move(a,b,ma,mb,R,st,c=(0,0),need=60):
    """b を (dy,dx) ずらすと a に一番合う量。字の無い画素だけで比べる"""
    H,W=a.shape; best=(1e9,c)                                         # 二乗で比べ、輪郭のずれを重く見る
    for dy in range(c[0]-R,c[0]+R+1):
        for dx in range(c[1]-R,c[1]+R+1):
            y0,y1,x0,x1=max(0,-dy),min(H,b.shape[0]-dy),max(0,-dx),min(W,b.shape[1]-dx)
            if y1-y0<8 or x1-x0<8: continue
            u=~(ma[y0:y1:st,x0:x1:st]|mb[y0+dy:y1+dy:st,x0+dx:x1+dx:st]); n=u.sum()
            if n<need: continue
            z=(a[y0:y1:st,x0:x1:st]-b[y0+dy:y1+dy:st,x0+dx:x1+dx:st])*u; e=float(np.sqrt((z*z).sum()/n))+.02*(abs(dy-c[0])+abs(dx-c[1]))
            if e<best[0]: best=(e,(dy,dx))
    return best
class Unburn:
    def __init__(s,video,chat,emote_dir,font,emoji,cfg,uuid):
        w,h=map(int,subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',str(video)],capture_output=True,text=True,check=True).stdout.strip().split('\n')[0].strip(',').split(','))
        cfg=json.loads(json.dumps(cfg)); cfg.setdefault('danmaku',{})['speed_seed']=uuid; s.r=720/h; s.W,s.w,s.h=w,1280,720; s.p=R.Params(h/1080,cfg); s.sh=R.TextShaper(font,emoji,s.p); s.bank=R.EmoteBank(emote_dir,s.p)
        M=sorted(((j['rel'],j['content']) for j in map(json.loads,open(chat,encoding='utf-8'))),key=lambda x:x[0]); s.placed=R.layout(M,s.sh,s.p); s.off={}
    def lanes(s,a,b):
        """時刻 a から b までに画面を通る字。レーンごとに (y, 速さ, 左端の位置, 濃さ, 白か黒か)"""
        p=s.p; O=[]
        for L in range(p.n_lanes):
            v=p.lane_speed[L]; W=int(s.W+(b-a)*v)+8; im=Image.new('L',(W,p.lane_h),0); pol=Image.new('L',(W,p.lane_h),128); d=ImageDraw.Draw(im); e=ImageDraw.Draw(pol); y=p.lane_h//2; n=0
            for rel,l,tok,w in s.placed:                               # 画面の右端を x=s.W として、時刻 a の時の位置で描く
                if l!=L: continue
                x=s.W+(rel-a)*v
                if x+w<0 or x>W: continue
                n+=1
                for k,val in tok:
                    if k=='emote':
                        g=s.bank.get(val)
                        if g:
                            q=Image.new('L',(p.emote_px,)*2,0)
                            for f in g['frames']: q=Image.fromarray(np.maximum(np.asarray(q),np.asarray(f.getchannel('A'))))      # 動く絵は、どの形の時も隠す
                            im.paste(255,(int(x+p.emote_pad/2),y-p.emote_px//2),q.point(lambda z:255 if z>8 else 0))
                        x+=p.emote_px+p.emote_pad
                    elif k=='j':
                        g=s.sh.render_emoji(val); g and im.paste(255,(int(x),y-g.height//2),g.getchannel('A').point(lambda z:255 if z>8 else 0)); x+=s.sh.run_width('j',val)
                    else:
                        d.text((x,y),val,font=s.sh.font,anchor='lm',fill=255,stroke_width=p.stroke,stroke_fill=255); e.text((x,y),val,font=s.sh.font,anchor='lm',fill=255,stroke_width=p.stroke,stroke_fill=0); x+=s.sh.font.getlength(val)
            if n: z=(round(W*s.r),round(p.lane_h*s.r)); O.append((round(p.lane_top[L]*s.r),v*s.r,np.asarray(im.resize(z,Image.BILINEAR)),np.asarray(pol.resize(z,Image.BILINEAR)).astype(np.float32)/127.5-1))
        return O
    def grab(s,f,z,n):
        """動画 f の z 秒から n コマ (1280x720)"""
        r=subprocess.run(['ffmpeg','-v','error','-ss',f'{max(0,z):.4f}','-i',str(f),'-frames:v',str(n),'-vf',f'fps={FPS},scale=1280:720','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout; k=len(r)//(s.w*s.h*3)
        return np.frombuffer(r[:k*s.w*s.h*3],np.uint8).reshape(k,s.h,s.w,3)
    def shift(s,im,t,near=None):
        """焼いた動画の時刻は、つなぎ目ごとに少しずつずれる。計算した字と写っている字が一番合うずれ(秒)を探す"""
        g=im.astype(np.float32).mean(2); b=np.asarray(Image.fromarray(g.clip(0,255).astype(np.uint8)).filter(ImageFilter.BoxBlur(max(3,6)))).astype(np.float32); g=np.clip(g-b,-60,60)
        r=.12 if near is not None else 2.5; c=near or 0; a=t+c-r; L=s.lanes(a,t+c+r); best=(0,None); D=np.arange(0,2*r+1e-6,1/240 if near is not None else 1/120)
        for x in D:
            u=q=0.
            for y,v,m,pol in L:
                o=int(round(x*v)); P=pol[:,o:o+s.w]; h=min(P.shape[0],s.h-y); G=g[y:y+h,:P.shape[1]]; P=P[:h]; u+=float((P*G).sum()); q+=float(np.abs(P).sum())
            if q>0 and u/q>best[0]: best=(u/q,x)
        return (best[1]+a-t if best[1] is not None else None),best[0]
    def mask(s,L,a,t):
        M=np.zeros((s.h,s.w),bool)
        for y,v,m,_ in L:
            o=int(round((t-a)*v)); P=m[:,o:o+s.w]; h=min(P.shape[0],s.h-y); M[y:y+h,:P.shape[1]]|=P[:h]>0
        k=7; return np.asarray(Image.fromarray((M*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(k)))>0
    def clean(s,f,z,t):
        """動画 f の z 秒(配信の t 秒)のコマ。戻り: (字を消した絵, 字が隠していた割合, 位置の合い具合, きれいに埋められなかった所)"""
        z0=max(0,z-HALF/FPS); V=s.grab(f,z0,2*HALF+1); c=min(len(V)-1,round((z-z0)*FPS)); t0=t-(z-z0)
        near=next((d for k,d in s.off.items() if abs(k-t)<=20),None); d,q=s.shift(V[c],t0+c/FPS,near)
        if near is not None and q<4: d,q=s.shift(V[c],t0+c/FPS)
        if d is not None and q>=8: s.off[t]=d
        elif any(rel<=t+3 and rel>=t-4 for rel,*_ in s.placed): raise RuntimeError('流れる字の位置が合わない')
        else: return Image.fromarray(V[c]),0.,0.,np.zeros((s.h,s.w),bool)                       # 字が無い所
        a=t0+d-.05; L=s.lanes(a,t0+d+len(V)/FPS+.05); m=s.mask(L,a,t0+d+c/FPS); o=V[c].copy(); left=m.copy()
        g0=V[c].astype(np.float32).mean(2); T=48; E=16
        C={}; K=sorted((k for k in range(len(V)) if abs(k-c)<=18 or (k-c)%3==0),key=lambda k:abs(k-c))[1:]; mk={}; gk={}; G={}; N={}; bad=np.zeros((s.h,s.w),bool)
        for thr in (5,11,18):                                               # よく合うコマから先に使う。合わないコマは使わない
            for k in K:                                                    # 近いコマから順に。手ぶれと顔の動きは、升目ごとに位置を合わせる
                if not left.any(): break
                if k not in mk:
                    mk[k]=s.mask(L,a,t0+d+k/FPS); gk[k]=V[k].astype(np.float32).mean(2); q_=move(g0[::4,::4],gk[k][::4,::4],m[::4,::4],mk[k][::4,::4],6,2)[1]; G[k]=(q_[0]*4,q_[1]*4)
                for y in range(0,s.h,T):
                    for x in range(0,s.w,T):
                        l=left[y:y+T,x:x+T]
                        if not l.any() or N.get((y,x),0)>=12: continue          # 12コマ続けて合わない升目は、動きが速い所。あきらめる
                        if (k,y,x) not in C: A,B=max(0,y-E),max(0,x-E); e,v=move(g0[A:y+T+E,B:x+T+E],gk[k],m[A:y+T+E,B:x+T+E],mk[k],5,3,(A+G[k][0],B+G[k][1])); C[k,y,x]=(e,v[0]-A,v[1]-B)
                        e,dy,dx=C[k,y,x]
                        if e>18: N[y,x]=N.get((y,x),0)+1
                        else: N[y,x]=0
                        if e>thr: continue
                        yy,xx=np.nonzero(l); Y,X=yy+y+dy,xx+x+dx; z_=(Y>=0)&(Y<s.h)&(X>=0)&(X<s.w); yy,xx,Y,X=yy[z_],xx[z_],Y[z_],X[z_]; ok=~mk[k][Y,X]
                        o[yy[ok]+y,xx[ok]+x]=V[k][Y[ok],X[ok]]; l[yy[ok],xx[ok]]=False
                        if thr>11: bad[yy[ok]+y,xx[ok]+x]=True
        bad|=left
        if left.any():
            x=o.astype(np.float32); w=(~left).astype(np.float32)
            for r in (3,7,15,31,63):
                n=blur(w,r); u=left&(n>.02)
                for ch in range(3): y=blur(x[...,ch]*w,r); o[...,ch][u]=np.clip(y[u]/n[u],0,255)
                left&=~u
                if not left.any(): break
        return Image.fromarray(o),float(m.mean()),round(q,1),bad
