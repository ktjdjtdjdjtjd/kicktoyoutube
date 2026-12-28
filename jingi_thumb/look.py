"""ジンギスカンのサムネの、確定した見た目(2026-12-28 本人「フィックスで大丈夫」)。
下に大きい1行、その上に色の札、左上に紫の帯。字と札が重ならない位置を計算で決める。AIは使わない"""
import os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageEnhance
import numpy as np
W,H=1280,720
REPO=Path(__file__).resolve().parents[1]; FD=Path(os.environ.get('JT_FONTS',REPO/'fonts'))
SER=str(FD/'NotoSerifJP.ttf'); SANS=str(FD/'NotoSansJP.ttf'); POP=str(REPO/'fonts/GenEiPOPle-Bk.ttf'); KEI=str(REPO/'fonts/keifont.ttf')
C={'r':(238,18,30),'y':(255,226,30),'w':(255,255,255)}
YT=(985,596,1280,720)      # YouTubeの長さの表示が乗る所。大きい1行はここに入れない
FLOOR=703; X0=26; MAXW=938; PX=214; GAP=9; PH=74; PMIN=40
KERN={'mix':.092,'rr':.070,'ww':.050}   # となり合う字の本体どうしの最短距離(字の大きさ比)
def F(p,px,wt=900):
    f=ImageFont.truetype(p,int(px))
    if p in(SER,SANS): f.set_variation_by_axes([wt])
    return f
def dil(a,n): 
    while n>0: k=min(n,8); a=a.filter(ImageFilter.MaxFilter(2*k+1)); n-=k
    return a
def rnd(a,n): return dil(a,n).filter(ImageFilter.GaussianBlur(max(1,n*.22))).point(lambda v:max(0,min(255,int((v-96)*4))))
def plate(im,parts,x,y,h,bg,skew=.16):
    """大きい1行のすぐ上に置く色の札"""
    S=3; f=F(SANS,h*.70*S); w=sum(f.getlength(s) for s,_ in parts)+h*.62*S; k=h*S*skew
    l=Image.new('RGBA',(int(w+k+20*S),int((h+20)*S)),(0,0,0,0)); d=ImageDraw.Draw(l); o=10*S
    d.polygon([(o+k-6*S,o-5*S),(o+k+w+6*S,o-5*S),(o+w+5*S,o+h*S+5*S),(o-7*S,o+h*S+5*S)],fill=(255,255,255,255))
    d.polygon([(o+k,o),(o+k+w,o),(o+w,o+h*S),(o,o+h*S)],fill=bg+(255,)); cx=o+k/2+h*.31*S
    for s,c in parts: d.text((cx,o+h*S*.5),s,font=f,fill=C[c],anchor='lm'); cx+=f.getlength(s)
    l=l.resize((l.width//S,l.height//S),Image.LANCZOS); s=Image.new('L',(l.width+40,l.height+40)); s.paste(l.split()[3],(22,26)); s=s.filter(ImageFilter.GaussianBlur(7)).point(lambda v:int(v*.6))
    im.paste((0,0,0),(x-30,y-30),s); im.paste(l,(x-10,y-10),l); return l.width
def note(im,t,x,y,px,rot=-5,fill=(255,255,255),edge=(150,0,20)):
    """物のそばに置く小さい手書き風の一言"""
    f=ImageFont.truetype(KEI,px); w=int(f.getlength(t)); a=Image.new('L',(w+80,px+80)); ImageDraw.Draw(a).text((40,40),t,font=f,fill=255); a=a.rotate(rot,Image.BICUBIC,expand=True)
    for c,n in(((255,255,255),round(px*.17)),(edge,round(px*.115))): im.paste(c,(x-40,y-40),rnd(a,n))
    im.paste(fill,(x-40,y-40),a); return w
def wipe(im,src,box,x,y,h,rot=3,col=(255,255,255)):
    c=src.crop(box); w=round(h*c.width/c.height); c=c.resize((w*2,h*2),Image.LANCZOS)
    f=Image.new('RGBA',(w*2+32,h*2+32),col+(255,)); f.paste(c,(16,16)); f=f.rotate(rot,Image.BICUBIC,expand=True); f=f.resize((f.width//2,f.height//2),Image.LANCZOS)
    s=Image.new('L',(f.width+60,f.height+60)); s.paste(f.split()[3],(34,38)); s=s.filter(ImageFilter.GaussianBlur(9)).point(lambda v:int(v*.65)); im.paste((0,0,0),(x-30,y-30),s); im.paste(f,(x,y),f)
def floor(im,y0,a=.62):
    """文字の下だけ少し暗く"""
    m=Image.fromarray(np.repeat((np.clip((np.arange(H)-y0)/(H-y0),0,1)**.8*255*a)[:,None],W,1).astype('uint8')); im.paste((0,0,0),(0,0),m)
def tag(im,date,x=0,y=18):
    """左端から出る紫の帯(名前)、白い札(アーカイブ)、小さい紫の札(日付)。四角いロゴ札にしない。幅は約200pxまで"""
    S=4; lay=Image.new('RGBA',(300*S,130*S),(0,0,0,0)); d=ImageDraw.Draw(lay)
    P=(112,48,176,255); Wt=(255,255,255,255); y0=0
    for t,px,h,bg,fg in (('ジンギスカン',27,43,P,Wt),('アーカイブ(コメあり)',16,27,Wt,(70,28,120,255)),(date,21,31,(74,30,122,255),Wt)):
        f=ImageFont.truetype(POP,px*S); r=d.textlength(t,font=f)+21*S
        d.polygon([(0,y0*S),(r+10*S,y0*S),(r,(y0+h)*S),(0,(y0+h)*S)],fill=bg); d.text((12*S,(y0+h/2)*S),t,font=f,fill=fg,anchor='lm'); y0+=h
    lay=lay.resize((300,130),Image.LANCZOS); sh=Image.new('L',(340,170)); sh.paste(lay.split()[3],(12,14)); sh=sh.filter(ImageFilter.GaussianBlur(5)).point(lambda v:int(v*.45))
    im.paste((0,0,0),(x-8,y-8),sh); im.paste(lay,(x,y),lay)
def need(c1,c2): return KERN['rr'] if c1==c2=='r' else KERN['mix'] if 'r' in (c1,c2) else KERN['ww']
def glyph(ch,f,px,sw):
    """太らせた後の字の本体。(左上の余白を引いた)行ごとの左端と右端"""
    P=int(px*.3); t=Image.new('L',(int(px*1.8),int(px*2))); ImageDraw.Draw(t).text((P,int(px*1.45)),ch,font=f,fill=255,anchor='ls',stroke_width=sw)
    a=np.asarray(t)>90; has=a.any(1); l=np.where(has,a.argmax(1),10**6)-P; r=np.where(has,a.shape[1]-1-a[:,::-1].argmax(1),-10**6)-P
    return l.astype(float),r.astype(float)
def gap(A,B,d):
    """AのうしろにBを置く時の最小の原点差。どの向きに測っても本体どうしがd以上離れる"""
    D=int(np.ceil(d)); m=-1e9; n=len(A)
    for dy in range(-D,D+1):
        h=np.sqrt(max(0,d*d-dy*dy)); a=A[max(0,-dy):n-max(0,dy)]; b=B[max(0,dy):n-max(0,-dy)]; m=max(m,float((a-b).max())+h)
    ra=A.max(); lb=B.min(); return max(m,ra-lb+d*.45)      # 入り組みすぎないよう、全体の幅でも少し離す
def bigline(parts,px=PX,bold=.016,e1=.042,e2=.075):
    """大きい1行を透明な絵として作り、縁と影まで含めた実際の墨の範囲を返す"""
    while True:
        sw=round(px*bold); L=[]; x=0; prev=None
        for s,c,k in parts:
            f=F(SER,px*k)
            for ch in s:
                l,r=glyph(ch,f,px,sw); x=-l.min() if prev is None else x+gap(prev[0],l,max(4,px*need(prev[1],c)+2))
                L.append((ch,f,x,c)); prev=(r,c)
        if x+prev[0].max()<=MAXW: break
        px-=2
    L=[(ch,f,round(x),c) for ch,f,x,c in L]
    o=round(px*(e2+.025)); base=H-60
    def draw(b):
        A=Image.new('L',(W,H)); R=Image.new('L',(W,H))
        for ch,f,x,c in L:
            for t in ([A,R] if c=='r' else [A]): ImageDraw.Draw(t).text((X0+x,b),ch,font=f,fill=255,anchor='ls',stroke_width=sw)
        return A,R
    A,R=draw(base); b=base+(FLOOR-8-A.getbbox()[3]); A,R=draw(b)     # 字の下端をそろえる
    out=rnd(A,o)
    if out.getbbox()[2]>YT[0]: return bigline(parts,px-2,bold,e1,e2)     # 縁まで含めて長さの表示の手前で止める
    return dict(L=L,px=px,b=b,sw=sw,A=A,R=R,out=out,top=out.getbbox()[1],right=out.getbbox()[2],e1=e1,e2=e2)
def chars_ok(g):
    """できた字の絵で確かめる: 本体どうしの重なり、赤い字の白い縁がとなりの本体に乗る画素"""
    M=[]
    for ch,f,x,c in g['L']:
        t=Image.new('L',(W,H)); ImageDraw.Draw(t).text((X0+x,g['b']),ch,font=f,fill=255,anchor='ls',stroke_width=g['sw']); M.append((t,c))
    bb=ee=0; mn=1e9
    for (a,ca),(b,cb) in zip(M,M[1:]):
        A,Bm=np.asarray(a)>90,np.asarray(b)>90; bb+=int((A&Bm).sum())
        ea=np.asarray(rnd(a,round(g['px']*g['e1'])))>128; eb=np.asarray(rnd(b,round(g['px']*g['e1'])))>128; ee+=int((ea&Bm).sum()+(eb&A).sum())
    return dict(本体の重なり=bb,縁が本体に乗る=ee)
def paint(im,g):
    px=g['px']; A=g['A']
    sh=rnd(A,round(px*g['e2'])).filter(ImageFilter.GaussianBlur(px*.05)); im.paste((0,0,0),(round(px*.02),round(px*.035)),sh)
    im.paste((255,255,255),(0,0),g['out']); im.paste((20,8,10),(0,0),rnd(A,round(px*g['e2']))); im.paste((255,255,255),(0,0),rnd(g['R'],round(px*g['e1'])))
    for ch,f,o,c in g['L']:
        t=Image.new('L',(W,H)); ImageDraw.Draw(t).text((X0+o,g['b']),ch,font=f,fill=255,anchor='ls',stroke_width=g['sw']); b=t.getbbox()
        c0=np.array(C[c],float); c1=np.array((255,190,0.)) if c=='y' else c0*{'r':.80,'w':.90}[c]
        k=np.linspace(0,1,b[3]-b[1])[:,None,None]; im.paste(Image.fromarray(np.repeat(c0*(1-k)+c1*k,b[2]-b[0],1).astype('uint8')),(b[0],b[1]),t.crop(b))
def words(im,plate_parts,bg,big_parts,px0=X0,face=None):
    """札は、大きい1行の縁の一番上からGAPだけ離して置く。幅が足りなければ札の字を縮める。最後に重なり0を確かめる"""
    g=bigline(big_parts); h=PH
    f=lambda h:sum(F(SANS,h*.70).getlength(s) for s,_ in plate_parts)+h*.62+h*.16+12
    while px0+f(h)>W-24 and h>PMIN: h-=2
    y=g['top']-GAP-5-h
    paint(im,g); before=im.copy(); plate(im,plate_parts,px0,y,h,bg)
    # 確かめ: 札の形(白い縁まで)と大きい1行の縁の重なり
    p=Image.new('L',(W,H)); ImageDraw.Draw(p).rectangle((px0-7,y-5,px0+f(h),y+h+5),fill=255)
    ov=int((np.minimum(np.asarray(p),np.asarray(g['out']))>40).sum()); q=np.asarray(g['out'])[YT[1]:YT[3],YT[0]:YT[2]]
    r=dict(px=g['px'],文字の上端=g['top'],札=(y-5,y+h+5),すき間=g['top']-(y+h+5),重なり画素=ov,時間表示との重なり=int((q>40).sum()),**chars_ok(g))
    assert ov==0 and r['すき間']>=GAP-1 and r['時間表示との重なり']==0 and r['本体の重なり']==0 and r['縁が本体に乗る']<=4,r
    return r
def part(im,i,n):
    """枠の印。左上の紫の帯のすぐ下、いつも同じ場所。1つだけなら出さない"""
    if n<2: return
    t={(1,2):'前編',(2,2):'後編'}.get((i,n),f'{i}/{n}')
    S=3; f=F(SANS,66*S); w=int(f.getlength(t)+44*S); h=86*S; l=Image.new('RGBA',(w+30*S,h+12*S),(0,0,0,0)); d=ImageDraw.Draw(l)
    d.polygon([(0,0),(w+20*S,0),(w+6*S,h+12*S),(0,h+12*S)],fill=(255,255,255,255)); d.polygon([(0,6*S),(w+12*S,6*S),(w,h+6*S),(0,h+6*S)],fill=(255,221,36,255))
    d.text((16*S+(w-30*S)/2,h/2+5*S),t,font=f,fill=(70,24,120),anchor='mm'); l=l.resize((l.width//S,l.height//S),Image.LANCZOS)
    s=Image.new('L',(l.width+40,l.height+40)); s.paste(l.split()[3],(14,24)); s=s.filter(ImageFilter.GaussianBlur(7)).point(lambda v:int(v*.55)); im.paste((0,0,0),(-10,120),s); im.paste(l,(0,130),l)
