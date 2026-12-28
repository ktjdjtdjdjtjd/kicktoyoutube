"""Kickの元映像から、要る所だけを取る。配信全体はダウンロードしない"""
import subprocess,tempfile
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
