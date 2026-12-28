"""投稿のあとに、使ったサムネと、赤に戻った時の理由を jingi-thumbs ブランチに残す
 python record.py --meta out/meta.json --jt jt --red thumb.jpg --work <ブランチを開いた場所> --run <実行記録のURL>"""
import argparse,json,shutil
from pathlib import Path
def rd(p):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return {}
WHY=dict(setup='部品の取り寄せに失敗',prep='文字起こしに失敗か時間切れ',make='サムネ作りに失敗か時間切れ')
def rows(meta,jt,run):
    u=rd(Path(jt,'used.json')).get('parts',[]); r=rd(Path(jt,'result.json')); s=rd(Path(jt,'steps.json')); P={x['i']:x for x in r.get('parts',[])}
    base='前のサムネに切り替え中' if s.get('switch')=='false' else next((v for k,v in WHY.items() if s.get(k)=='failure'),'新しいサムネが届かなかった')
    return [dict(date=meta['date'],title=meta['title'],uuid=meta['uuid'],i=x['i'],n=x['n'],thumb=x['thumb'],why='' if x['thumb']=='new' else x.get('why') or P.get(x['i'],{}).get('why') or base,
        plate=P.get(x['i'],{}).get('plate',''),big=P.get(x['i'],{}).get('big',''),scene=P.get(x['i'],{}).get('scene',''),yen=P.get(x['i'],{}).get('yen',0),url=x['url'],run=run) for x in u]
def main():
    a=argparse.ArgumentParser(); [a.add_argument('--'+k,required=True) for k in ('meta','jt','red','work','run')]; a=a.parse_args()
    meta=rd(a.meta); W=Path(a.work); d=f"{meta['date']}_{meta['uuid'][:8]}"; D=W/d; shutil.rmtree(D,ignore_errors=True); D.mkdir(); L=rows(meta,a.jt,a.run)
    for x in L:
        f=Path(a.jt,f"{x['i']}.jpg") if x['thumb']=='new' else Path(a.red) if x['thumb']=='red' else None
        if f and f.exists(): x['image']=f"{d}/{x['i']}_{x['thumb']}.jpg"; shutil.copy(f,W/x['image'])
    I=[x for x in (rd(W/'index.json').get('rows') or []) if x['uuid']!=meta['uuid']]+L; I.sort(key=lambda x:(x['date'],x['uuid'],x['i']),reverse=True)
    (W/'index.json').write_text(json.dumps(dict(rows=I),ensure_ascii=False,indent=1),encoding='utf-8')
    e=lambda t:str(t).replace('|','／').replace('\n',' '); k=dict(new='新しいサムネ',red='今の赤いサムネ',none='付けられなかった')
    (W/'README.md').write_text('# ジンギスカンのサムネの記録\n\n新しい順。画像は各行のリンク。\n\n|日付|枠|使ったサムネ|言葉|赤に戻った理由|円|動画|実行記録|\n|--|--|--|--|--|--|--|--|\n'+'\n'.join(f"|{x['date']} {e(x['title'])}|{x['i']}/{x['n']}|"+(f"[{k[x['thumb']]}]({x['image']})" if x.get('image') else k[x['thumb']])+f"|{e(x['plate'])} {e(x['big'])}|{e(x['why'])}|{x['yen']}|[YouTube]({x['url']})|[記録]({x['run']})|" for x in I)+'\n',encoding='utf-8')
    print(json.dumps(L,ensure_ascii=False,indent=1))
if __name__=='__main__': main()
