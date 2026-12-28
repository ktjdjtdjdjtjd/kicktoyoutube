"""料金のかからない準備: コメント、盛り上がりの山、その前後の文字起こし。鍵は使わない
 python prep.py --uuid U --out prep/0 [--chatpack out]"""
import argparse,json,os,re,sys,time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import kick_api,chat_fetch
from plan import resolve_meta_any
import slots
from source import open_src
SLUG='zingisukan2525'
def sample(cid,st,ofs):
    """決めた時刻から約5秒ずつのコメント"""
    seen={}
    def one(o):
        for m in kick_api.get_chat_window(cid,(st+timedelta(seconds=o)).strftime('%Y-%m-%dT%H:%M:%SZ')):
            try: r=(chat_fetch.parse_dt(m['created_at'])-st).total_seconds()
            except Exception: continue
            if o-1<=r<o+6: seen[m.get('id') or (r,m.get('content'))]=(r,str(m.get('content') or ''))
    with ThreadPoolExecutor(6) as e: list(e.map(one,ofs))
    return sorted(seen.values())
def main():
    a=argparse.ArgumentParser(); a.add_argument('--uuid',required=True); a.add_argument('--out',required=True); a.add_argument('--chatpack',default=''); a=a.parse_args(); o=Path(a.out); o.mkdir(parents=True,exist_ok=True); T0=time.time()
    cp=Path(a.chatpack or 'x'); dense=(cp/'chat.jsonl').exists(); step=10 if dense else 15
    m=json.loads((cp/'meta.json').read_text(encoding='utf-8')) if dense else resolve_meta_any(SLUG,a.uuid)
    if dense and (m.get('uuid')!=a.uuid or m.get('slug')!=SLUG): raise SystemExit('取ったコメントが別の配信の物')
    if dense and os.environ.get('JT_SEG'): m['source']='seg:'+os.environ['JT_SEG']      # Kickから消えた配信だけ。コメントは投稿の時に取った物
    if not m.get('source'): raise SystemExit('元映像が無い')
    st=chat_fetch.parse_dt(m['start_time']); dur=float(m['duration_s'])      # 日付は動画の題名と同じ物(plan.py の date)を使う
    meta=dict(uuid=a.uuid,title=m['title'],duration_s=dur,date=m.get('date') or str(m['start_time'])[:10],start=str(m['start_time']),source=m['source'])
    chat=[(float(j['rel']),str(j['content'])) for j in map(json.loads,open(cp/'chat.jsonl',encoding='utf-8'))] if dense else sample(m['channel_id'],st,range(0,int(dur),15))
    print('コメント',len(chat),'全部' if dense else '15秒ごとの抜き取り',round(time.time()-T0),'秒',flush=True)
    b=[0]*(int(dur//step)+1)
    for t,_ in chat:
        if 0<=t<dur: b[int(t//step)]+=1
    S=slots.slots(dur); P=[slots.peaks(b,s,dur,step=step,win=240) for s in S]
    if not dense:
        for ps in P:
            for p in ps: p['rate']=round(p['rate']*3,2); chat+=sample(m['channel_id'],st,range(int(p['start']),int(p['end']),5))
        chat=sorted(set(chat))
    keep=[(round(t,1),re.sub(r'\[emote:\d+:[^\]]*\]','',c).strip()) for t,c in chat if any(p['start']-10<=t<=p['end']+10 for ps in P for p in ps)]
    src=open_src(m['source']); from faster_whisper import WhisperModel; w=WhisperModel('small',device='cpu',compute_type='int8'); tr=[]
    try: from chapters import load_glossary; hint='、'.join(load_glossary()[0])[:200]
    except Exception as e: print('用語集なし',repr(e)[:80]); hint=None
    for p in sorted((p for ps in P for p in ps),key=lambda p:p['start']):
        t0=src.audio(max(0,p['start']-60),min(dur,p['end']+60),'w.wav'); n=len(tr)
        tr+=[(round(t0+g.start,1),g.text.strip()) for g in w.transcribe('w.wav',language='ja',beam_size=1,initial_prompt=hint or None,vad_filter=True)[0] if g.text.strip()]
        print('文字起こし',slots_h(p['start']),len(tr)-n,'行',round(time.time()-T0),'秒',flush=True)
    (o/'prep.json').write_text(json.dumps(dict(meta=meta,slots=S,peaks=P,chat=keep,tr=sorted(set(tr)),dense=dense),ensure_ascii=False),encoding='utf-8')
def slots_h(t): t=int(t); return f'{t//3600}:{t//60%60:02d}:{t%60:02d}'
if __name__=='__main__': main()
