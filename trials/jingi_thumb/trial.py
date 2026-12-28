"""全自動の試作。場面、言葉、コマ、切り抜き、配置まで通しで作る。YouTubeにも公開中のサムネにも触らない
 python trial.py --prep prep --out out --cap 150 --spent 0 [--only 0,1] [--replay dir]"""
import argparse,json,os,sys,traceback
from pathlib import Path
from PIL import Image
import scene,frames,cutout,layout
from money import Money,Over,Refused
TEXT='gemini-flash-latest'                                      # 章立てと同じ
EXCLUDE={'01a2b58c-8170-75c6-84d7-a1647fc68162':[(1880,1945)]}  # 個人の書類が写る所。使わない
def text(mo,parts,schema,what):
    for _ in range(2):
        j=mo.send(TEXT,frames.body(parts,schema),'文字',what,12)
        try: return json.loads(''.join(p.get('text','') for p in j['candidates'][0]['content']['parts'] if not p.get('thought')))
        except Exception: pass
    raise ValueError(what+'の返事を読めない')
def sec(t):
    try: q=[int(x) for x in str(t).split(':')]; return sum(v*60**k for k,v in enumerate(reversed(q)))
    except Exception: return None
def one(d,k,used,src,mo,out,col):
    S=d['slots'][k]; ps=d['peaks'][k]; meta=d['meta']; mmdd=meta['date'][5:].replace('-','/'); W=lambda n,x:(out/n).write_text(json.dumps(x,ensure_ascii=False,indent=1),encoding='utf-8')
    if not ps: return dict(mode='今のサムネに戻す',why='場面の候補がない')
    q=scene.build(meta,S,ps,d['chat'],d['tr'],used); (out/'2_場面を選ぶ文.txt').write_text(q,encoding='utf-8'); log=[]
    dead=set(); ban=''
    for _ in range(2):                                          # 使えるコマが無ければ、場面から選び直す(言葉も変わる)
        q=scene.build(meta,S,ps,d['chat'],d['tr'],used,dead); add=''      # 使えなかった候補は資料から外す
        for n in range(3):
            s=text(mo,[{"text":q+ban+add}],scene.SCHEMA,f'場面 {n+1}回目'); e=scene.check(s,ps,S,used,q)
            if s.get('peak') in dead: e.append('使えない候補を選んだ')
            if not e: break
            log.append(e); add='\n\n前の答えの直す所: '+'、'.join(e)
        else: return dict(mode='今のサムネに戻す',why='場面の答えが検査に通らない',log=log)
        W('3_場面.json',s); big=''.join(x['t'] for x in s['big']); p=ps[s['peak']-1]
        T=[t for t in frames.times(p,center=sec(s['time'])) if not any(a<=t<=b for a,b in EXCLUDE.get(meta['uuid'],[]))]
        F=[(t,im) for t,im in src.frames(T) if frames.usable(frames.score(im))]; r=dict(picks=[],inset_frame=0,why='明るさとぶれで全部外れた'); got=None
        if F:
            sh=frames.sheet([x[1] for x in F]); sh.save(out/f"4_一覧_候補{s['peak']}.jpg",quality=85)
            r=text(mo,[{"text":frames.PICK.format(words=big,want=s['want_in_frame'])},frames.jpg(sh)],frames.PICK_S,'コマ選び'); W('5_コマ.json',dict(r,times=[x[0] for x in F]))
        ins=F[r['inset_frame']-1] if 1<=r.get('inset_frame',0)<=len(F) else None
        for f in [x for x in r['picks'][:3] if 1<=x<=len(F)]:
            t,im=F[f-1]; w=ins and r['inset_frame']!=f
            g=text(mo,[{"text":frames.DET.format(inset=frames.INS.format(what=s['note'] or s['want_in_frame']) if w else frames.NOI)},frames.jpg(im)]+([frames.jpg(ins[1])] if w else []),frames.DET_S,'顔の位置')
            log.append(dict(コマ=t,**g))
            if not g['ok'] or len(g['face'])!=4: continue
            y0,x0,y1,x1=g['face']; face=(x0*1.28,y0*.72,x1*1.28,y1*.72); mouth=g['mouth_bottom']*.72
            if not(face[3]-face[1]>60 and face[0]<face[2] and face[1]<mouth<=face[3]+20): log.append('顔の位置がおかしい'); continue
            bx=None
            if w and g['inset_ok'] and len(g['inset_box'])==4:
                a,b,c,e=g['inset_box']; bx=(b*1.28,a*.72,e*1.28,c*.72)
                if bx[2]-bx[0]<120 or bx[3]-bx[1]<90: bx=None
            L=lambda m:layout.compose(im,m,face,mouth,[(x['t'],x['c'],.8 if x.get('small') else 1) for x in s['big']],[(x['t'],x['c']) for x in s['plate']],mmdd,S['i'],S['n'],bx,ins[1] if bx else None,s['note'] if bx else '',col=col)
            z,info=L(None)                                      # 料金を使う前に、置けるかを確かめる
            if z is None and L(Image.new('L',(1280,720),255))[0] is None: log.append(info); continue
            got=(t,im,g,L,z,info,bool(bx)); break
        if got: break
        dead.add(s['peak']); log.append(dict(候補=s['peak'],使えるコマなし=r['why'])); ban=f"\n\n候補{'、'.join(map(str,sorted(dead)))}は使えるコマが無かったので外した。残りの候補から選ぶ。"
        if len(dead)>=len(ps): break
    if not got: return dict(mode='今のサムネに戻す',why='使えるコマがない',log=log)
    t,im,g,L,z,info,hasin=got; im.save(out/'6_元のコマ.png'); m=None; ck=[]
    for n in range(2):
        blue=cutout.image(mo.send(cutout.MODEL,cutout.body(im,g['holding']),'画像',f'切り抜き {n+1}回目',14))
        if blue is None: ck.append('画像が返らない'); continue
        blue.save(out/f'8_切り抜き{n+1}.png'); q=cutout.matte(blue); c=cutout.check(im,blue,q); ck.append(c)
        if c['合格']: m=q; break
    if m is not None:
        y,i2=L(m)
        if y is not None: z,info=y,i2
        else: m=None; ck.append(i2)
    if z is None: return dict(mode='今のサムネに戻す',why='切り抜きに失敗し、切り抜きなしでは置けない',check=ck,log=log)
    z.convert('RGB').save(out/'thumb.jpg',quality=92)
    return dict(mode='新しいサムネ' if m is not None else '切り抜きなしの新しいサムネ',big=big,plate=''.join(x['t'] for x in s['plate']),note=s['note'] if hasin else '',場面=scene.hms(p['start']),順位=s['peak'],コマ=scene.hms(t),題名の言葉=s['use_title'],check=ck,layout={a:str(b) for a,b in info.items()},log=log)
def main():
    a=argparse.ArgumentParser(); a.add_argument('--prep',required=True); a.add_argument('--out',required=True); a.add_argument('--cap',type=float,default=150); a.add_argument('--spent',type=float,default=0); a.add_argument('--only',default=''); a=a.parse_args()
    from source import Src; from plan import resolve_meta_any
    O=Path(a.out); O.mkdir(parents=True,exist_ok=True); mo=Money(O/'料金.json',min(a.cap,150),a.spent); R=[]; byt={}; stop=''
    for i,f in enumerate(sorted(Path(a.prep).glob('*/prep.json'))):
        d=json.loads(f.read_text(encoding='utf-8')); key=f.parent.name.split('-')[-1]
        if a.only and key not in a.only.split(','): continue
        used=byt.setdefault(d['meta']['title'],[]); src=None
        for k,S in enumerate(d['slots']):
            o=O/f"{key}-{S['i']}"; o.mkdir(exist_ok=True); r=dict(why=stop,mode='止めた')
            if not stop:
                try:
                    src=src or Src(resolve_meta_any('zingisukan2525',d['meta']['uuid'])['source']); r=one(d,k,used,src,mo,o,int(key)%4)
                except (Over,Refused) as e: stop=str(e); r=dict(mode='止めた',why=stop)
                except Exception as e: r=dict(mode='今のサムネに戻す',why=repr(e)[:200]); (o/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
            if r.get('big'): used.append(r['big'])
            R.append(dict(配信=d['meta']['title'],日付=d['meta']['date'],枠=S['mark'] or '1本',id=o.name,**r)); (O/'result.json').write_text(json.dumps(R,ensure_ascii=False,indent=1),encoding='utf-8')
            print(o.name,r['mode'],r.get('big',''),r.get('why',''),f'ここまで{mo.total():.1f}円',flush=True)
    mo.save()
if __name__=='__main__': main()
