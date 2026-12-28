"""料金の記録と上限。1回送るごとに、返ってきた使用量から計算する。上限を超えそうなら送らない。
単価は2026-12-28に公式の料金ページで確認(USD / 100万トークン)"""
import json,os,time,urllib.error,urllib.request
from pathlib import Path
YEN=165                                                       # 少し高めに見る
IMG=dict(inp=1.50,text=7.50,image=30.0); FLASH={'gemini-3.8-flash':(.75,3.75)}; OTHER=(1.50,9.00)      # 知らないモデルは高い方で数える
class Over(Exception): pass
class Refused(Exception): pass
class Money:
    def __init__(s,path,cap,spent=0): s.path=Path(path); s.cap=cap; s.base=spent; s.rows=[]
    def total(s): return s.base+sum(r['円'] for r in s.rows)
    def send(s,model,body,kind,what,worst):
        """worst=この1回でかかりうる最大の円"""
        if s.total()+worst>s.cap: raise Over(f'上限{s.cap}円に近いので送らない(ここまで{s.total():.1f}円、次は最大{worst}円)')
        for k in range(3):
            q=urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','x-goog-api-key':os.environ['GEMINI_API_KEY']})
            try: j=json.loads(urllib.request.urlopen(q,timeout=300).read()); break
            except urllib.error.HTTPError as e:
                t=e.read().decode('utf-8','replace')[:900]; s.rows.append({'種類':kind,'何':what,'円':0,'失敗':f'HTTP {e.code} {t}'}); s.save()
                if e.code in (429,500,502,503,504) and k<2: time.sleep(20*(k+1)); continue
                raise Refused(f'{kind} HTTP {e.code}: {t[:300]}')
        u=j.get('usageMetadata',{}); v=j.get('modelVersion',model); i=u.get('promptTokenCount',0); th=u.get('thoughtsTokenCount',0); out=u.get('candidatesTokenCount',0)
        if kind=='画像':
            im=sum(d.get('tokenCount',0) for d in u.get('candidatesTokensDetails',[]) if d.get('modality')=='IMAGE') or max(out,1680); usd=(i*IMG['inp']+(max(0,out-im)+th)*IMG['text']+im*IMG['image'])/1e6
        else:
            a,b=FLASH.get(v,OTHER); usd=(i*a+(out+th)*b)/1e6
        s.rows.append({'種類':kind,'何':what,'円':round(usd*YEN,3),'usd':round(usd,6),'model':v,'入力':i,'考える':th,'出力':out}); s.save(); return j
    def save(s): s.path.write_text(json.dumps(dict(上限=s.cap,これまで=s.base,合計円=round(s.total(),2),文字=round(sum(r['円'] for r in s.rows if r['種類']=='文字'),2),画像=round(sum(r['円'] for r in s.rows if r['種類']=='画像'),2),rows=s.rows),ensure_ascii=False,indent=1),encoding='utf-8')
