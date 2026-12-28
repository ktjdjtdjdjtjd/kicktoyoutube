"""swap.py の確かめ。YouTubeを偽物にして、保存、付け替え、読み返し、途中の失敗、戻しを通す(送らない)"""
import datetime,json,sys,tempfile
from io import BytesIO
from pathlib import Path
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).parent)); import swap
def jpg(c,q=92,t=''): im=Image.new('RGB',(1280,720),c); ImageDraw.Draw(im).rectangle((100,100,700,500),fill=(255-c[0],c[1],90)); b=BytesIO(); im.save(b,'JPEG',quality=q); return b.getvalue()
def main():
    T=Path(tempfile.mkdtemp()); (T/'state').mkdir(); sw=T/'sw'; sw.mkdir(); swap.R=T; swap.time.sleep=lambda s:None
    def st(u,n,slug='zingisukan2525'):
        P=[dict(id=f'{u}v{i}') for i in range(1,n+1)]; (T/f'state/{u}.json').write_text(json.dumps(dict(slug=slug,status='done',yt_url='https://www.youtube.com/watch?v='+P[0]['id'],title='題',start_time='2026-12-14 09:00:00',**({'parts':P} if n>1 else {}))))
    for u,n in (('a',1),('b',2),('c',1),('d',1),('e',1)): st(u,n)
    st('k',1,'220ninimaru'); (sw/'ready').mkdir()
    for u,n in (('a',1),('b',2),('d',1),('e',1),('k',1)): (sw/'ready'/u).mkdir(); [(sw/'ready'/u/f'{i}.jpg').write_bytes(jpg((20*i,120,200))) for i in range(1,n+1)]
    pub={v:jpg((200,30,30)) for v in ('av1','bv1','bv2','cv1','dv1','ev1','kv1')}; old=dict(pub); sent=[]
    swap.fetch=lambda v:pub[v]; swap.videos=lambda yt,ids:{i:dict(snippet=dict(title='【ジンギスカン】題'+(f'（{i[-1]}/2）' if i[0]=='b' else '')),status=dict(privacyStatus='public')) for i in ids if i!='ev1'}
    class E(Exception): resp=type('r',(),dict(status=403))
    def put(v,f): sent.append(v); pub[v]=(lambda b:(Image.open(f).convert('RGB').save(b,'JPEG',quality=70),b.getvalue())[1])(BytesIO())
    U=['a','b','c','d','e','k','zz']; H=lambda h:datetime.datetime(2026,12,29,h,0,tzinfo=swap.JST)
    swap.now=lambda:H(4); assert not swap.inwindow() and swap.inwindow(H(5)) and swap.inwindow(H(9)) and not swap.inwindow(H(10))
    L,S=swap.plan(sw,U,'check',None); assert swap.apply(sw,None)==0 and not sent and pub==old; assert {u for u,_ in S}=={'c','k','zz'} and [t['id'] for t in L if t['skip']]==['ev1']; assert {f.stem for f in (sw/'before').iterdir()}=={'av1','bv1','bv2','dv1'}
    print('OK 確かめだけでは何も送らず、前の画像は残る。画像の無い物、ほかの配信者、消えた動画は飛ばす')
    swap.plan(sw,U,'swap',None); assert swap.apply(sw,put)==1 and not sent; print('OK 5時前は送らない'); swap.plan(sw,['a'],'swap',None,True); q=[]; swap.apply(sw,lambda v,f:q.append(v),tries=1); assert q==['av1']; (sw/'log.json').unlink(); print('OK 今すぐと決めた時だけ、時間の外でも送る')
    swap.now=lambda:H(5); (sw/'before/dv1.jpg').rename(T/'x'); swap.plan(sw,['a'],'swap',None); p=json.loads((sw/'plan.json').read_text()); swap.plan(sw,['d'],'swap',None); (sw/'before/dv1.jpg').unlink(); assert swap.apply(sw,put)==1 and not sent; (T/'x').rename(sw/'before/dv1.jpg'); print('OK 前の画像が保存されていない動画には送らない')
    n=[0]
    def lim(v,f):
        n[0]+=1
        if n[0]==3: raise E('quota')
        put(v,f)
    swap.plan(sw,U,'swap',None); assert swap.apply(sw,lim)==1 and sent==['av1','bv1'] and pub['bv2']==old['bv2'] and pub['dv1']==old['dv1']; print('OK 回数の上限で断られたら、残りは今のサムネのまま止まる')
    swap.plan(sw,U,'swap',None); assert swap.apply(sw,put)==0 and sent==['av1','bv1','bv2','dv1']; print('OK もう一度動かすと、残りだけ付く')
    assert all((sw/f'before/{v}.jpg').read_bytes()==old[v] for v in ('av1','bv1','bv2','dv1')); print('OK 前の画像は、やり直しても上書きされない')
    swap.plan(sw,['a'],'restore',None); assert swap.apply(sw,lambda v,f:None,tries=2)==1; print('OK 送っても表示が変わらなければ、できたとは書かない')
    swap.now=lambda:H(20); sent.clear(); swap.plan(sw,['all'],'restore',None); assert swap.apply(sw,put)==0 and len(sent)==4 and all(swap.diff(pub[v],old[v])<6 for v in sent); print('OK 全部を前の画像に戻せる(時間を問わない)')
    sent.clear(); swap.plan(sw,['all'],'restore',None); assert swap.apply(sw,put)==0 and len(sent)==4; swap.now=lambda:H(5); (sw/'log.json').unlink(); sent.clear(); put('av1',sw/'ready/a/1.jpg'); sent.clear(); swap.plan(sw,['all'],'restore',None); assert swap.apply(sw,put)==0 and sent==['av1']; print('OK 記録が無くても、付いた物だけを探して戻せる')
    import re; swap.re=type('r',(),dict(fullmatch=staticmethod(lambda p,x:len(x)==1)))
    swap.hold(sw,['a','b/2'],True); sent.clear(); swap.plan(sw,['a','b','d'],'swap',None); assert swap.apply(sw,put)==0 and sent==['bv1','dv1']; swap.hold(sw,['a','b/2'],False); swap.plan(sw,['a','b','d'],'swap',None); assert swap.apply(sw,put)==0 and sent==['bv1','dv1','av1','bv2']; print('OK 外すと決めた配信と枠には送らない。やめれば付く')
    for x in (['q'],['a/9'],['a/x']):
        try: swap.hold(sw,x,True); raise AssertionError(x)
        except SystemExit: pass
    print('OK 書き間違いの名前は止める')
    print((sw/'README.md').read_text(encoding='utf-8')[:900])
if __name__=='__main__': main()
