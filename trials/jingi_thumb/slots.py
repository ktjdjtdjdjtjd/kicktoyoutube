"""配信の長さから枠を計算し、枠ごとに場面の候補(コメントの山)を出す。お金はかからない"""
import math,json
MAX_S=11.5*3600                      # yt_upload.py と同じ値。片方だけ変えない
def slots(dur):
    n=max(1,math.ceil(dur/MAX_S)); s=dur/n
    return [dict(i=i+1,n=n,start=i*s,end=(i+1)*s,mark='' if n==1 else ('前編','後編')[i] if n==2 else f'{i+1}/{n}') for i in range(n)]
def counts(chat_jsonl,dur,step=10):
    b=[0]*(int(dur//step)+1)
    for l in open(chat_jsonl,encoding='utf-8'):
        try:t=float(json.loads(l)['rel'])
        except Exception: continue
        if 0<=t<dur: b[int(t//step)]+=1
    return b
def peaks(b,slot,dur,step=10,win=240,k=5,sep=600,guard=300,edge=60):
    """枠の中だけで山を探す。配信の最初と最後の5分、枠の境目の1分は使わない。山どうしは10分以上離す"""
    lo=max(guard if slot['i']==1 else 0,slot['start']+(edge if slot['i']>1 else 0)); hi=min(slot['end']-(edge if slot['i']<slot['n'] else 0),dur-guard)
    w=win//step; p=[0]
    for v in b: p.append(p[-1]+v)
    c=[((p[min(len(b),j+w)]-p[j])/win,j*step) for j in range(len(b)) if j*step>=lo and j*step+win<=hi]
    out=[]
    for r,t in sorted(c,reverse=True):
        if r<=0 or len(out)==k: break
        if all(abs(t-o['start'])>=sep for o in out): out.append(dict(start=t,end=t+win,rate=round(r,2)))
    return out
