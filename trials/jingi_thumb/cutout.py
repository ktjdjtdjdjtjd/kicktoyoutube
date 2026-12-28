"""人物の切り抜きの型を作る文と、出来た型の検査。完成画像の顔と部屋は元の画素のまま"""
import base64,io
import numpy as np
from PIL import Image
MODEL='gemini-nano-banana-3'
PROMPT='この写真から人物だけを切り抜いてください。{hold}人物以外の部分はすべて、影も模様もない完全に均一な青一色（#0000FF）で塗りつぶします。人物の輪郭は髪の毛先まで正確に残し、光、影、縁取り、ぼかしは足さないでください。人物の顔、表情、髪、肌、服、腕の位置、大きさ、向き、明るさは一切変えないでください。構図と比率は元の写真と同じにしてください。'
def body(im,holding=''):
    b=io.BytesIO(); im.save(b,'PNG'); h=f'人物が手に持っている{holding}も残します。' if holding else ''
    return {"contents":[{"parts":[{"text":PROMPT.format(hold=h)},{"inline_data":{"mime_type":"image/png","data":base64.b64encode(b.getvalue()).decode()}}]}],
            "generationConfig":{"responseModalities":["IMAGE"],"imageConfig":{"aspectRatio":"16:9","imageSize":"2K"}}}
def image(j):
    p=[q for c in j.get('candidates',[]) for q in c.get('content',{}).get('parts',[]) if 'inlineData' in q or 'inline_data' in q]
    return Image.open(io.BytesIO(base64.b64decode((p[-1].get('inlineData') or p[-1]['inline_data'])['data']))).convert('RGB') if p else None
def matte(blue): a=np.asarray(blue.resize((1280,720),Image.LANCZOS)).astype(float); v=a[...,2]-a[...,:2].max(2)-20; return Image.fromarray((255-np.clip(v*1.5,0,255)).astype('uint8'))
def check(src,blue,m):
    """顔や体が変わっていないか。ずれ0、差が平均6以下、人の面積が画面の6〜75%なら合格"""
    S,R,A=[np.asarray(x.resize((1280,720))).astype(float) for x in (src,blue,m)]; A=A>250; best=None
    for dx in range(-3,4):
        for dy in range(-3,4):
            q=np.roll(S,(-dy,-dx),(0,1)); d=np.abs(R.mean(2)-q.mean(2))[8:-8,8:-8][A[8:-8,8:-8]].mean()
            if best is None or d<best[0]: best=(float(d),dx,dy)
    ar=float(A.mean()); return dict(差=round(best[0],2),ずれ=best[1:],面積=round(ar,3),合格=bool(best[0]<=6 and best[1:]==(0,0) and .06<=ar<=.75))
