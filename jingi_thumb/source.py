"""Kickの元映像から、要る所だけを取る。配信全体はダウンロードしない"""
import subprocess,tempfile,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
class Src:
    def __init__(s,url):
        import kick_api
        s.s=kick_api.session(); s.c={}; s.base=url.rsplit('/',1)[0]; m=s.get(url).text; L=m.splitlines(); V=[]
        for i,l in enumerate(L):
            if l.strip().endswith('.m3u8') and not l.startswith('#'):
                h=0
                for t in L[i-1].split(','):
                    if 'RESOLUTION=' in t: h=int(t.split('x')[-1])
                V.append((h,l.strip()))
        V.sort(); s.hi=s.segs(next((v for h,v in V if h>=720),V[-1][1])); s.lo=s.segs(next((v for h,v in V if h>=1),V[0][1]))
    def get(s,u):
        for k in range(4):
            try:
                r=s.s.get(u,timeout=60)
                if r.status_code==200: return r
            except Exception: pass
            import time; time.sleep(2*(k+1))
        raise RuntimeError('元映像を取れない')
    def segs(s,var):
        d=var.rsplit('/',1)[0] if '/' in var else ''; t=0; q=0; o=[]
        for l in s.get(f'{s.base}/{var}').text.splitlines():
            if l.startswith('#EXTINF:'): q=float(l.split(':')[1].split(',')[0])
            elif l and not l.startswith('#'): o.append((t,q,f'{s.base}/{d}/{l}' if d else f'{s.base}/{l}')); t+=q
        return o
    def frame(s,t):
        a,q,u=next((x for x in reversed(s.hi) if x[0]<=t),s.hi[0])
        with tempfile.TemporaryDirectory() as d:
            f=Path(d,'a.ts'); 
            b=s.c.get(u) or s.get(u).content; s.c[u]=b              # 前後のコマは同じ部品にあるので、取り直さない
            if len(s.c)>40: s.c.pop(next(iter(s.c)),None)
            f.write_bytes(b); o=Path(d,'o.png')
            for z in (min(t-a,max(0,q-.6)),0):
                subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-ss',f'{z:.2f}','-frames:v','1','-vf','scale=1280:720',str(o)],check=False)
                if o.exists(): return Image.open(o).convert('RGB').copy()
        raise RuntimeError('コマを取れない')
    def frames(s,ts):
        def one(t):
            try: return t,s.frame(t)
            except Exception: return t,None
        with ThreadPoolExecutor(4) as e: return [x for x in e.map(one,ts) if x[1]]
    def audio(s,a,b,wav):
        L=[x for x in s.lo if x[0]+x[1]>a and x[0]<b]
        with tempfile.TemporaryDirectory() as d:
            with ThreadPoolExecutor(6) as e: D=list(e.map(lambda x:s.get(x[2]).content,L))
            f=Path(d,'a.ts'); f.write_bytes(b''.join(D)); subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-vn','-ac','1','-ar','16000',str(wav)],check=True)
        return L[0][0]
    def pick(s,ts): return s.frames(ts)
    def spoil(s,t,box=None): return 0.
class SegSrc(Src):
    lock=threading.Lock()
    """Kickから消えた配信。GitHubに90日残る、投稿の時に焼いた動画(コメント入り)から取る。seg_000.mp4 から順につながっている"""
    def __init__(s,d,chat=()):
        s.d=Path(d); F=sorted(s.d.glob('**/seg_*.mp4'),key=lambda f:f.name); s.t=[0]; s.chat=sorted(chat); s.f=F; s.u=None; s.B={}
        if not F or [int(f.stem.split('_')[1]) for f in F]!=list(range(len(F))): raise RuntimeError('残っている動画が揃っていない')
        for f in F: s.t.append(s.t[-1]+float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(f)],capture_output=True,text=True,check=True).stdout))
    def at(s,t): k=max(i for i,a in enumerate(s.t[:-1]) if a<=max(0,t)); return s.f[k],max(0,t)-s.t[k]
    def frame(s,t):
        """流れるコメントを消したコマ。字の位置が合わなければ使わない"""
        import json,unburn
        f,z=s.at(t); m=json.loads(Path('out/meta.json').read_text(encoding='utf-8'))
        with s.lock: s.u=s.u or unburn.Unburn(s.f[0],'out/chat.jsonl','out/emotes','fonts/BIZUDPGothic-Regular.ttf','fonts/NotoColorEmoji.ttf',json.loads(Path('config.json').read_text(encoding='utf-8')),m['uuid'])
        im,cov,q,s.B[t]=s.u.clean(f,z,t); print('コマ',round(t,1),'字の割合',round(cov,2),'合い',q,'消し跡',round(s.spoil(t),3),flush=True); return im
    def spoil(s,t,box=None):
        """消し跡が残っていそうな割合。box の中だけ、無ければ大きい文字に隠れない上の7割"""
        a,b,c,d=map(int,box or (0,0,1280,504)); x=s.B.get(t); x=x[max(0,b):d,max(0,a):c] if x is not None else None; return float(x.mean()) if x is not None and x.size else 0.
    def crowd(s,t): return sum(len(c) for r,c in s.chat if t-6<=r<=t+.2)
    def pick(s,ts):
        """決めた時刻の前後2秒で、流れている字が一番少ない所にずらす"""
        return s.frames(sorted({min((round(t+k/2,1) for k in range(-4,5) if t+k/2>1),key=lambda x:(s.crowd(x),abs(x-t))) for t in ts}))
    def audio(s,a,b,wav):
        with tempfile.TemporaryDirectory() as d:
            W=[]
            for k,f in enumerate(s.f):
                x,y=max(a,s.t[k]),min(b,s.t[k+1])
                if y-x>.2: W.append(Path(d,f'{k}.wav')); subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{x-s.t[k]:.2f}','-t',f'{y-x:.2f}','-i',str(f),'-vn','-ac','1','-ar','16000',str(W[-1])],check=True)
            Path(d,'l').write_text(''.join(f"file '{w}'\n" for w in W)); subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(Path(d,'l')),str(wav)],check=True)
        return a
def open_src(url,chat=()): return SegSrc(url[4:],chat) if url.startswith('seg:') else Src(url)
