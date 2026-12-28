"""公開済みの動画のサムネを、用意してある画像に付け替える。前の画像は必ず先に保存する
 python swap.py plan  --sw sw --uuids "u1 u2" --mode check|swap|restore   … YouTubeの動画を確かめ、今の画像を sw/before に保存
 python swap.py apply --sw sw                                             … 付け替えて、YouTubeから読み返す(modeがcheckなら何もしない)
sw = jingi-thumb-swap ブランチ。ready/<uuid>/<枠>.jpg が付ける画像、before/<動画ID>.jpg が前の画像"""
import argparse,datetime,io,json,random,re,sys,time,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(R/'scripts'))
SLUG='zingisukan2525'; JST=datetime.timezone(datetime.timedelta(hours=9)); OPEN,CLOSE=5,10      # 公開中のサムネを変えてよい時間(本人 12/28)
now=lambda:datetime.datetime.now(JST)
def inwindow(t=None): return OPEN<=(t or now()).hour<CLOSE
def fetch(vid):
    """YouTubeに出ている今のサムネ。古い写しを避けるため、毎回違う番号を付ける"""
    q=urllib.request.Request(f'https://i.ytimg.com/vi/{vid}/maxresdefault.jpg?n={random.randrange(10**9)}',headers={'Cache-Control':'no-cache'})
    with urllib.request.urlopen(q,timeout=30) as r: return r.read()
def diff(a,b):
    from PIL import Image,ImageChops,ImageStat
    f=lambda x:Image.open(io.BytesIO(x)).convert('RGB').resize((320,180)); return round(sum(ImageStat.Stat(ImageChops.difference(f(a),f(b))).mean)/3,1)
def isimg(b):
    from PIL import Image
    im=Image.open(io.BytesIO(b)); return im.format=='JPEG' and im.size==(1280,720) and len(b)<2_000_000
def videos(yt,ids):
    r=yt.videos().list(part='snippet,status',id=','.join(ids)).execute(); return {x['id']:x for x in r.get('items',[])}
def targets(uuids,ready):
    """[(uuid,枠,本数,動画ID,題名)]。画像が本数ぶん揃っていない配信は、丸ごと飛ばす"""
    T=[]; S=[]
    for u in uuids:
        try: s=json.loads((R/f'state/{u}.json').read_text(encoding='utf-8'))
        except Exception: S.append((u,'台帳に無い')); continue
        if s.get('slug')!=SLUG or s.get('status')!='done' or 'v=' not in (s.get('yt_url') or ''): S.append((u,'ジンギスカンの公開済みの動画ではない')); continue
        P=s.get('parts') or [dict(id=s['yt_url'].split('v=')[-1])]; n=len(P); F=[ready/u/f'{i}.jpg' for i in range(1,n+1)]
        if len(list((ready/u).glob('*.jpg')))!=n or not all(f.exists() and isimg(f.read_bytes()) for f in F): S.append((u,'用意した画像が無いか、本数が合わない')); continue
        T+=[dict(uuid=u,i=i,n=n,id=p['id'],title=s['title'],date=s['start_time'][:10]) for i,p in enumerate(P,1)]
    return T,S
def service():
    from googleapiclient.discovery import build
    from yt_upload import channel_settings,get_credentials
    c=get_credentials(channel_settings(json.loads((R/'config.json').read_text(encoding='utf-8')),SLUG)['yt_token_env']); return build('youtube','v3',credentials=c),c
def held(sw):
    f=sw/'hold.txt'; return set(f.read_text(encoding='utf-8').split()) if f.exists() else set()
def hold(sw,names,on):
    """付け替えから外す配信 (uuid か uuid/枠)。用意が無い名前は、書き間違いとして止める"""
    for x in names:
        u,_,i=x.partition('/')
        if not (re.fullmatch(r'[0-9a-f-]{36}',u) and (sw/'ready'/u).is_dir() and (not i or (i.isdigit() and (sw/'ready'/u/f'{i}.jpg').exists()))): raise SystemExit(f'用意した画像に無い名前: {x}')
    H=held(sw)|set(names) if on else held(sw)-set(names); (sw/'hold.txt').write_text(''.join(x+'\n' for x in sorted(H)),encoding='utf-8'); print('外している配信',sorted(H) or 'なし',flush=True)
def plan(sw,uuids,mode,yt,anytime=False):
    B=sw/'before'; B.mkdir(exist_ok=True); L=[]
    sent={x['id'] for x in rd(sw/'log.json') if x.get('mode')=='swap' and x['result'].startswith(('付いた','送った'))}; every=mode=='restore' and uuids==['all']; H=held(sw)
    if every: uuids=sorted(x.name for x in (sw/'ready').iterdir() if x.is_dir())                            # 記録を残す前に止まった時も戻せるように、用意した配信を全部見る
    T,S=targets(uuids,sw/'ready'); V={}
    for k in range(0,len(T),50): V.update(videos(yt,[t['id'] for t in T[k:k+50]]))
    for t in T:
        v=V.get(t['id']); f=B/f"{t['id']}.jpg"; new=(sw/'ready'/t['uuid']/f"{t['i']}.jpg").read_bytes(); t['skip']=''
        try:
            if not v: t['skip']='YouTubeに動画が無い'
            elif 'ジンギスカン' not in v['snippet']['title'] or (t['n']>1 and f"（{t['i']}/{t['n']}）" not in v['snippet']['title']): t['skip']='題名が違う動画'
            else:
                t['privacy']=v['status']['privacyStatus']; cur=fetch(t['id']); t['now_new']=diff(cur,new)
                if not isimg(cur): t['skip']='今の画像を保存できない'
                elif mode=='restore':
                    if not f.exists(): t['skip']='前の画像が無い'
                    elif every and t['id'] not in sent and t['now_new']>=6: t['skip']='付け替えていない'
                elif mode=='swap' and (t['uuid'] in H or f"{t['uuid']}/{t['i']}" in H): t['skip']='外すと決めた動画'
                elif t['now_new']<6: t['skip']='もう新しいサムネ'
                elif not f.exists(): f.write_bytes(cur)                       # 最初に保存した物だけが「前の画像」。あとから上書きしない
        except Exception as e: t['skip']='今の画像を読めない '+type(e).__name__
        print(t['date'],f"{t['i']}/{t['n']}",t['id'],t.get('privacy',''),'今との差',t.get('now_new'),t['skip'] or 'よし',flush=True); L.append(t)
    for u,w in S: print('飛ばす',u,w,flush=True)
    (sw/'plan.json').write_text(json.dumps(dict(mode=mode,anytime=anytime,targets=L,skipped=S),ensure_ascii=False,indent=1),encoding='utf-8'); return L,S
def rd(p):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return []
def apply(sw,setter,gap=15,tries=20,wait=30,run=''):
    p=rd(sw/'plan.json'); G=[t for t in p['targets'] if not t['skip']]; log=rd(sw/'log.json'); stop=''; D=[]
    if p['mode']=='check': print('確かめだけ。公開中のサムネは変えていない',len(G),'枚は付け替えられる'); return 0
    img=lambda t:(sw/'before'/f"{t['id']}.jpg" if p['mode']=='restore' else sw/'ready'/t['uuid']/f"{t['i']}.jpg")
    for t in G:
        r='' if (sw/'before'/f"{t['id']}.jpg").exists() else '前の画像が保存されていない'
        if not r and not stop and p['mode']=='swap' and not p.get('anytime') and not inwindow(): stop=f'{OPEN}時から{CLOSE}時の外'
        r=r or stop
        if not r:
            try: setter(t['id'],img(t)); D.append(t); time.sleep(gap)
            except Exception as e:
                r='YouTubeが断った '+type(e).__name__; c=getattr(getattr(e,'resp',None),'status',0); print(t['id'],str(e)[:300],flush=True)
                if c in (401,403,429): stop='YouTubeの回数の上限か権限で止めた'
        t['result']=r or '送った'; print(t['date'],t['i'],t['id'],t['result'],flush=True)
    W=list(D)
    for k in range(tries):                                                   # 送っただけでは信じない。YouTubeに出ている画像が変わるまで見る
        for t in list(W):
            try:
                cur=fetch(t['id']); a,b=diff(cur,img(t).read_bytes()),diff(cur,(sw/'before'/f"{t['id']}.jpg" if p['mode']=='swap' else sw/'ready'/t['uuid']/f"{t['i']}.jpg").read_bytes())
                if a<6 and a<b: t['result']='戻した' if p['mode']=='restore' else '付いた'; W.remove(t); print(t['id'],t['result'],a,b,flush=True)
            except Exception as e: print(t['id'],'読み返せない',type(e).__name__,flush=True)
        if not W: break
        time.sleep(wait)
    for t in W: t['result']='送ったが、YouTubeの表示はまだ前のまま'
    S=[dict(uuid=u,i=0,n=0,id='',title='',date='',result='飛ばした: '+w) for u,w in p['skipped']]+[dict(t,result='飛ばした: '+t['skip']) for t in p['targets'] if t['skip']]
    log=[dict(at=now().isoformat(timespec='seconds'),mode=p['mode'],run=run,**{k:t.get(k) for k in ('uuid','i','n','id','title','date','result')}) for t in G+S]+log
    (sw/'log.json').write_text(json.dumps(log,ensure_ascii=False,indent=1),encoding='utf-8'); e=lambda x:str(x).replace('|','／')
    (sw/'README.md').write_text('# 公開済みの動画のサムネの付け替え\n\n新しい順。前の画像は before/ に全部ある。\n\n|日時|配信|枠|結果|動画|付ける画像|前の画像|\n|--|--|--|--|--|--|--|\n'+'\n'.join(f"|{x['at'][5:16]}|{x['date']} {e(x['title'])}|{x['i']}/{x['n']}|{e(x['result'])}|{x['id'] and '[YouTube](https://www.youtube.com/watch?v='+x['id']+')'}|{x['id'] and '[新]('+'ready/'+x['uuid']+'/'+str(x['i'])+'.jpg)'}|{x['id'] and '[前](before/'+x['id']+'.jpg)'}|" for x in log)+'\n',encoding='utf-8')
    ok=sum(t['result'] in ('付いた','戻した') for t in G); print(f"{ok}枚できた / 送ったのは{len(D)}枚 / 対象{len(p['targets'])}枚 {stop}",flush=True)
    return 0 if ok==len(G) else 1
def main():
    a=argparse.ArgumentParser(); a.add_argument('do'); a.add_argument('--sw',default='sw'); a.add_argument('--uuids',default=''); a.add_argument('--mode',default='check'); a.add_argument('--anytime',default=''); a.add_argument('--run',default=''); a=a.parse_args(); sw=Path(a.sw)
    if a.do=='plan' and a.mode in ('hold','unhold'): hold(sw,a.uuids.replace(',',' ').split(),a.mode=='hold'); return
    if a.do=='plan':
        if a.mode=='swap' and a.anytime!='true' and not inwindow(): raise SystemExit(f'今は{now():%H:%M}。付け替えは{OPEN}時から{CLOSE}時の間だけ')
        plan(sw,a.uuids.replace(',',' ').split(),a.mode,service()[0],a.anytime=='true'); return
    if rd(sw/'plan.json')['mode']=='check': apply(sw,None); return
    from yt_upload import set_thumbnail
    c=service()[1]; sys.exit(apply(sw,lambda v,f:set_thumbnail(c,v,f),run=a.run))
if __name__=='__main__': main()
