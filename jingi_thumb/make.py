"""新しいサムネを枠ごとに1枚ずつ作る。YouTubeには触らない。作れなかった枠は result.json に理由を残し、投稿の側が今の赤いサムネを使う
 python make.py --prep prep --out jt --cap-each 12"""
import argparse,json,os,sys,traceback
from pathlib import Path
from PIL import Image
import scene,frames,layout
from frames import near
from money import Money,Over,Refused
TEXT='gemini-flash-latest'                                      # 章立てと同じ
CRISP=.24                                                        # 小窓のくっきり度の下限(ぶれたケーキ0.19、読める服0.25)
SPOIL=.015                                                       # コメントを消した跡が、顔にこれより多く残るコマは使わない
def text(mo,parts,schema,what,out=2000,worst=2):
    b=frames.body(parts,schema); b['generationConfig']['maxOutputTokens']=out
    for _ in range(2):
        j=mo.send(TEXT,b,'文字',what,worst)
        try: return json.loads(''.join(p.get('text','') for p in j['candidates'][0]['content']['parts'] if not p.get('thought')))
        except Exception: pass
    raise ValueError(what+'の返事を読めない')
def sec(t):
    try: q=[int(x) for x in str(t).split(':')]; return sum(v*60**k for k,v in enumerate(reversed(q)))
    except Exception: return None
def words(mo,q,ps,used,W,log):
    """場面2つと言葉3案ずつを1回で出させ、答えを知らない読み手に見せて、伝わる案だけを残す。[(場面,[(言葉,点)])]"""
    add=''; best=[]
    for n in range(3):
        r=text(mo,[{"text":q+add}],scene.SCHEMA,f'場面 {n+1}回目',4000,4); W(f'3_場面{n+1}.json',r); ok,e=scene.check(r,ps,used,q)
        L=[(s,w) for s in ok for w in s['words']]
        if L:
            g=text(mo,[{"text":scene.ask_read(L)}],scene.READ_S,'言葉だけで伝わるか'); G={x['id']:f"{x['guess']}（{x['about']}の話）" for x in g['answers']}
            z=text(mo,[{"text":scene.ask_judge(L,G)}],scene.JUDGE_S,'伝わり方の採点'); Z={x['id']:x for x in z['results']}
            T=[dict(札=scene.txt(w['plate']),大=scene.txt(w['big']),受け取り=G.get(k,''),点=Z.get(k,{}).get('score',0),なぜ=Z.get(k,{}).get('why','')) for k,(s,w) in enumerate(L)]; log.append(T)
            R=[(s,w,t['点']) for (s,w),t in zip(L,T)]; best+=[x for x in R if x[2]>=2]
            if best: break
            e+=[f"「{t['札']} {t['大']}」は伝わらない: {t['なぜ']}" for t in T[:4]]
        log.append(e); add='\n\n前の答えの直す所: '+'、'.join(e[:8])
    o=[]; [o.append(x[0]) for x in best if x[0] not in o]
    return [(s,sorted(((w,p) for t,w,p in best if t is s),key=lambda x:-x[1])) for s in o]      # 場面の順のまま、場面ごとに伝わる順(同点は先の案)
def inset(mo,src,F,show,must,mmdd):
    """言葉の物の小窓。写っているコマの前後も取り、一番くっきりした物を使う。ぶれた物しか無ければ使わない"""
    C=[F[x-1] for x in show if 1<=x<=len(F)][:2]
    if not C: return None
    C=(C+[y for t,_ in C for y in near(src,t,(-.6,.6))])[:6]
    r=text(mo,[{"text":frames.INS.format(n=len(C),must=must)}]+[frames.jpg(im) for _,im in C],frames.INS_S,'小窓の範囲'); o=[]
    for x in r['items']:
        if x['ok'] and len(x['box'])==4 and 1<=x['n']<=len(C):
            b=frames.px(x['box']); t,im=C[x['n']-1]
            if b[2]-b[0]>=120 and b[3]-b[1]>=90 and src.spoil(t,b)<=.03: o.append((frames.crispness(im,b),t,im,b))
    o.sort(key=lambda v:-v[0]); return o[0] if o and o[0][0]>=CRISP else None
def make(w,pt,must,s,p,F,sh,src,mo,out,S,mmdd,col,W,log):
    """1つの場面と1つの言葉で、コマを選んで組む。出来なければ None"""
    big,pl=scene.txt(w['big']),scene.txt(w['plate'])
    r=text(mo,[{"text":frames.PICK.format(words=pl+' '+big,want=s['want_in_frame'],must=must or 'なし')},frames.jpg(sh)],frames.PICK_S,'コマ選び'); W(f"5_コマ_候補{s['peak']}.json",dict(r,words=big,times=[x[0] for x in F]))
    ins=None; tried=False
    for f in [x for x in r['picks'][:4] if 1<=x<=len(F)]:
        t,im=F[f-1]; det=lambda im:text(mo,[{"text":frames.DET.format(must=must or 'なし')},frames.jpg(im)],frames.DET_S,'顔の位置'); g=det(im); log.append(dict(コマ=t,**g))
        if len(g['face'])!=4: continue
        c0=frames.crispness(im,frames.px(g['face']))
        if c0<.32:                                            # 顔が少しぶれていたら、すぐ前後の、顔がもっとくっきりしたコマに替える
            c=[(frames.crispness(x,frames.px(g['face'])),y,x) for y,x in near(src,t,(-.6,-.4,-.2,.2,.4,.6)) if src.spoil(y,frames.px(g['face']))<=SPOIL]; m=max(c,key=lambda v:v[0]) if c else (0,)
            if m[0]>c0*1.2: t,im=m[1],m[2]; g=det(im); log.append(dict(コマ=t,くっきり=[c0,m[0]],**g))
        if not g['ok'] or len(g['face'])!=4: continue
        face=frames.px(g['face']); mouth=g['mouth_bottom']*.72
        if not(face[3]-face[1]>60 and face[0]<face[2] and face[1]<mouth<=face[3]+20): log.append('顔の位置がおかしい'); continue
        if src.spoil(t,face)>SPOIL: log.append('顔にコメントの消し跡が残る'); continue
        obj=frames.px(g['object_box']) if must and g['object_ok'] and len(g['object_box'])==4 else None
        L=lambda x:layout.compose(im,None,face,mouth,[(y['t'],y['c'],.8 if y.get('small') else 1) for y in w['big']],[(y['t'],y['c']) for y in w['plate']],mmdd,S['i'],S['n'],x and x[3],x and x[2],(s['note'] or must)[:scene.MAXNOTE] if x else '',col=col,obj=obj,others=[frames.px(b) for b in g['others'] if len(b)==4])
        z,info=L(None)
        if z is None: log.append(info); continue
        if must and not(obj and info['物が見える割合']>=.35):   # 物が写っていないか、字にほとんど隠れる → 小窓で見せる
            if not tried: ins=inset(mo,src,F,r['show']+([f] if obj else []),must,mmdd); tried=True
            if ins is None: log.append(f'「{must}」がはっきり写ったコマが無い'); break
            z,info=L(ins)
            if z is None or not info['小窓']: log.append('小窓を置く所が無い'); continue
        v=text(mo,[{"text":frames.LOOK.format(must=must or 'なし')},frames.jpg(z.convert('RGB'))],frames.LOOK_S,'仕上がりの確認'); log.append(dict(仕上がり=v))
        bad=[n for n,b in (('物が分からない',must and not v['object_clear']),('顔がぶれている',v['photo_blurry']),('小窓がぶれている',v['inset_blurry']),('ほかの人の顔',v['other_face']),('個人の情報',v['private'])) if b]
        if bad: log.append(bad); continue
        im.save(out/'6_元のコマ.png'); ins and ins[2].save(out/'7_小窓の元.png'); W('8_組む材料.json',dict(words=w,face=face,mouth=mouth,obj=obj,inset=ins and ins[3],note=s['note'] or must,date=mmdd,i=S['i'],n=S['n'],col=col))
        z.convert('RGB').save(out/'thumb.jpg',quality=92)
        return dict(mode='新しいサムネ',big=big,plate=pl,note=(s['note'] or must) if ins else '',出来事=s['fact'],物=must,伝わり=pt,場面=scene.hms(p['start']),順位=s['peak'],コマ=scene.hms(t),layout={a:str(b) for a,b in info.items()},log=log)
def one(d,k,used,src,mo,out,col):
    S=d['slots'][k]; ps=d['peaks'][k]; meta=d['meta']; mmdd=meta['date'][5:].replace('-','/'); W=lambda n,x:(out/n).write_text(json.dumps(x,ensure_ascii=False,indent=1),encoding='utf-8')
    if not ps: return dict(mode='今のサムネに戻す',why='場面の候補がない')
    log=[]; dead=set()
    for rnd in range(2):                                          # 2つの場面がどちらも駄目なら、その2つを外してもう一度だけ選ぶ
        if len(dead)>=len(ps): break
        q=scene.build(meta,S,ps,d['chat'],d['tr'],used,dead); (out/f'2_場面を選ぶ文{rnd+1}.txt').write_text(q,encoding='utf-8')
        for s,C in words(mo,q,ps,used,W,log):
            if s['peak'] in dead: continue
            dead.add(s['peak']); p=ps[s['peak']-1]
            T=frames.times(p,n=24,center=sec(s['time']))
            F=[(t,im) for t,im in src.pick(T) if frames.usable(frames.score(im)) and src.spoil(t)<=.06]
            if not F: log.append(f"候補{s['peak']}: 明るさとぶれで全部外れた"); continue
            sh=frames.sheet([x[1] for x in F]); sh.save(out/f"4_一覧_候補{s['peak']}.jpg",quality=85); M=lambda w:'' if w['must_show'].strip() in ('なし','無し') else w['must_show'].strip()
            for w,pt in C[:1]+[c for c in C[1:] if not M(c[0])][:1]:      # 1番の言葉の物が写っていなければ、物が要らない言葉に替える
                z=make(w,pt,M(w),s,p,F,sh,src,mo,out,S,mmdd,col,W,log)
                if z: return z
    return dict(mode='今のサムネに戻す',why='伝わる言葉か、使えるコマが無い',log=log)
def trace(log):
    """実行記録に出す分だけ。言葉と点と落ちた理由。発言やコメントは出さない"""
    for x in log:
        if isinstance(x,list): print('  ',' / '.join(f"{t['札']} {t['大']}={t['点']}" if isinstance(t,dict) else str(t).split(':')[0][:60] for t in x),flush=True)
        elif isinstance(x,str): print('  ',x[:120],flush=True)
def main():
    a=argparse.ArgumentParser(); a.add_argument('--prep',required=True); a.add_argument('--out',required=True); a.add_argument('--cap-each',type=float,default=12); a=a.parse_args()
    from source import open_src
    O=Path(a.out); O.mkdir(parents=True,exist_ok=True); d=json.loads(Path(a.prep,'prep.json').read_text(encoding='utf-8')); m=d['meta']; N=len(d['slots'])
    mo=Money(Path('jt_work_cost.json'),a.cap_each*N); R=dict(uuid=m['uuid'],title=m['title'],date=m['date'],n=N,parts=[]); used=[]; src=None; stop=''
    for k,S in enumerate(d['slots']):
        w=Path('jt_work',str(S['i'])); w.mkdir(parents=True,exist_ok=True); r=dict(why=stop); b=mo.total()
        if not stop:
            try: src=src or open_src(m['source'],d['chat']); r=one(d,k,used,src,mo,w,int(m['date'][-2:])%4)
            except Over: stop='料金の上限'; r=dict(why=stop)
            except Refused as e: stop='AIに送れない '+' '.join(str(e).split()[1:3]); r=dict(why=stop)
            except Exception as e: r=dict(why='途中で失敗 '+type(e).__name__); traceback.print_exc()
        f=w/'thumb.jpg'; ok=bool(r.get('big')) and f.exists() and f.stat().st_size<2_000_000 and Image.open(f).size==(1280,720)
        if ok: used.append(r['big']); f.replace(O/f"{S['i']}.jpg")
        trace(r.get('log',[]))
        R['parts'].append(dict(i=S['i'],mark=S['mark'],new=ok,why='' if ok else r.get('why') or '出来た画像が使えない',plate=r.get('plate',''),big=r.get('big',''),scene=r.get('場面',''),frame=r.get('コマ',''),yen=round(mo.total()-b,2)))
        R['yen']=round(mo.total(),2); t=O/'result.tmp'; t.write_text(json.dumps(R,ensure_ascii=False,indent=1),encoding='utf-8'); t.replace(O/'result.json')      # 途中で止められても、出来た枠は使える
        print(S['mark'] or '1本','新しいサムネ' if ok else '今の赤いサムネ',r.get('plate',''),r.get('big',''),'' if ok else r.get('why',''),f'ここまで{mo.total():.1f}円',flush=True)
if __name__=='__main__': main()
