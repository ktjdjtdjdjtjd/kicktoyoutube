"""投稿の時のコメント一式 (chatpack) は3日で消える。90日残る seg-* の中のコメントから、同じ形の out/ を作り直す。料金なし
seg の側では絵文字が名前だけになっているので、emote_names.json で番号に戻す (字の並びを焼いた時と同じに計算するため)
 python repack.py --uuid U --segs segs --out out"""
import argparse,json,re,shutil
from pathlib import Path
import emotes
HERE=Path(__file__).parent
def namer(N):
    """名前だけになった絵文字を [emote:番号:名前] に戻す関数。短い名前 (7字まで) は、ほかの英数字とつながっていない時だけ"""
    long=re.compile('|'.join(map(re.escape,sorted((n for n in N if len(n)>7),key=lambda n:(-len(n),n)))))
    rx=re.compile('(?:'+'|'.join(map(re.escape,sorted(N,key=lambda n:(-len(n),n))))+')+'); one=re.compile('|'.join(map(re.escape,sorted(N,key=lambda n:(-len(n),n)))))
    w=lambda c:c.isascii() and c.isalnum()
    mark=lambda k:f'[emote:{N[k.group(0)]}:{k.group(0)}]'
    def f(s):
        def g(m):
            a,b=m.span()
            if (a and w(s[a-1])) or (b<len(s) and w(s[b])): return long.sub(mark,m.group(0))
            return one.sub(mark,m.group(0))
        return rx.sub(g,s)
    return f
def load(segs,uuid,N):
    f=namer(N); M=[]
    for p in sorted(Path(segs).glob('**/seg_*-comments.json')):
        j=json.loads(p.read_text(encoding='utf-8'))
        if j.get('kickId')!=uuid: raise SystemExit('残っているコメントが別の配信の物')
        M+=[(int(m['id'].rsplit('-',1)[1]),float(j['sourceStartSeconds'])+m['seconds'],f(m['text'])) for m in j['messages']]
    if not M: raise SystemExit('コメントが残っていない')
    return [(r,t) for _,r,t in sorted(M)]
def main():
    a=argparse.ArgumentParser(); a.add_argument('--uuid',required=True); a.add_argument('--segs',required=True); a.add_argument('--out',default='out'); a=a.parse_args(); o=Path(a.out); (o/'emotes').mkdir(parents=True,exist_ok=True)
    d=json.loads(Path('state',a.uuid+'.json').read_text(encoding='utf-8')); M=load(a.segs,a.uuid,json.loads((HERE/'emote_names.json').read_text(encoding='utf-8')))
    (o/'chat.jsonl').write_text(''.join(json.dumps(dict(rel=r,content=t),ensure_ascii=False)+'\n' for r,t in M),encoding='utf-8')
    (o/'meta.json').write_text(json.dumps(dict(slug=d['slug'],uuid=a.uuid,source='seg',title=d['title'],duration_s=d['duration_s'],start_time=d['start_time'],date=str(d['start_time'])[:10]),ensure_ascii=False),encoding='utf-8')
    I=emotes.collect_ids(M)
    try: import kick_api; emotes.download_missing(I,'emotes',session=kick_api.session())
    except Exception as e: print('絵文字を取り足せない',repr(e)[:100])
    n=0
    for i in I:
        f=emotes.find_file('emotes',i)
        if f: shutil.copy2(f,o/'emotes'/f.name); n+=1
    print('コメント',len(M),'絵文字',len(I),'画像あり',n)
if __name__=='__main__': main()
