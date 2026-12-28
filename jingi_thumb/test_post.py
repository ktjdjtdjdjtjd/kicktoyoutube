"""投稿の側の確かめ。yt_upload.py の本物の流れを、YouTubeに送る所だけ偽物に替えて通す
 python test_post.py --uuid U --parts 1 --expect red|new [--deny-new]   /   python test_post.py --others OLD.py"""
import argparse,contextlib,hashlib,importlib.util,json,os,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(R/'scripts'))
def load(p): s=importlib.util.spec_from_file_location('yt_'+hashlib.md5(str(p).encode()).hexdigest()[:6],p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def post(y,args,n,deny=lambda p:False):
    """YouTubeに送ったはずの物を順に返す"""
    C=[]; F=[Path(f'part_{k:03d}.mp4') for k in range(n)]; [f.write_bytes(b'x') for f in F]
    def up(creds,path,title,desc,tags,cat,priv): C.append(['動画',title,desc,tags,cat,priv]); return {'id':f'TEST{sum(c[0]=="動画" for c in C)}'}
    def th(creds,vid,p):
        if deny(str(p)): C.append(['断られた',vid,str(p)]); raise RuntimeError('わざと断る')
        C.append(['サムネ',vid,str(p),hashlib.sha256(Path(p).read_bytes()).hexdigest()])
    y.get_credentials=lambda e:e; y.split_for_upload=lambda v:([(f,k*10.0) for k,f in enumerate(F)],n*10.0); y.upload=up; y.set_thumbnail=th; y.wait_upload_accepted=lambda *a:C.append(['受理を待つ',a[1]]); y.probe_duration=lambda p:10.0
    sys.argv=['yt_upload.py','final.mp4']+args; os.environ.pop('GITHUB_OUTPUT',None)
    with contextlib.redirect_stdout(sys.stderr): y.main()
    return C
def meta(slug,uuid,title,date): Path('out').mkdir(exist_ok=True); Path('out/meta.json').write_text(json.dumps(dict(slug=slug,uuid=uuid,title=title,date=date,url=f'https://kick.com/{slug}/videos/{uuid}')),encoding='utf-8')
def main():
    a=argparse.ArgumentParser(); a.add_argument('--uuid'); a.add_argument('--parts',type=int,default=1); a.add_argument('--expect',default='red'); a.add_argument('--deny-new',action='store_true'); a.add_argument('--others'); a=a.parse_args()
    if not Path('thumb.jpg').exists(): Path('thumb.jpg').write_bytes(b'\xff\xd8\xffRED')
    y=load(R/'scripts/yt_upload.py')
    if a.others:                                               # ほかの配信者は、変える前とまったく同じに動くか
        o=load(Path(a.others))
        for s in ('220ninimaru','hashimotokun78','tenguchan0186'):
            for n in (1,3):
                meta(s,'u','題名','2026-12-28'); A=['--meta','out/meta.json','--privacy','','--thumb','thumb.jpg']; x,z=post(o,A,n),post(y,A,n); assert x==z,(s,n); print('同じ',s,f'{n}本',len(x),'回の呼び出し')
        return
    s=json.loads((R/f'state/{a.uuid}.json').read_text(encoding='utf-8')); meta(s['slug'],a.uuid,s['title'],s['start_time'][:10])
    C=post(y,['--meta','out/meta.json','--privacy','','--thumb','thumb.jpg','--new-thumbs','jt'],a.parts,lambda p:a.deny_new and p!='thumb.jpg'); U=json.loads(Path('jt/used.json').read_text(encoding='utf-8'))['parts']
    T=[c for c in C if c[0]=='サムネ']; print(json.dumps(U,ensure_ascii=False,indent=1)); assert sum(c[0]=='動画' for c in C)==a.parts and len(T)==a.parts,'投稿かサムネが欠けた'
    W=(a.expect.split(',')*a.parts)[:a.parts]
    for i,(c,u,e) in enumerate(zip(T,U,W),1): got='red' if c[2]=='thumb.jpg' else 'new'; assert got==u['thumb']==e,(got,u,e); assert got=='red' or c[2]==f'jt/{i}.jpg'
    print('OK',a.expect,a.parts,'本')
if __name__=='__main__': main()
