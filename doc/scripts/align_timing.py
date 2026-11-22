"""Pause-based chunked alignment: cut narration at silences, transcribe each chunk -> reliable coarse timing."""
import json,sys,subprocess,numpy as np
from faster_whisper import WhisperModel
wav,model,out=sys.argv[1:4]
raw=subprocess.run(["ffmpeg","-v","error","-i",wav,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout
a=np.frombuffer(raw,np.float32); sr=16000; hop=800
e=np.array([np.sqrt((a[i:i+hop]**2).mean()) for i in range(0,len(a)-hop,hop)])
sil=e<e.max()*0.03
pauses=[];i=0
while i<len(sil):
    if sil[i]:
        j=i
        while j<len(sil) and sil[j]: j+=1
        if (j-i)*hop/sr>=0.3: pauses.append(((i+j)/2)*hop/sr)
        i=j
    else: i+=1
dur=len(a)/sr; cuts=[0.0]
for p in pauses:
    if p-cuts[-1]>=5.0: cuts.append(p)
if dur-cuts[-1]<3: cuts[-1]=dur
else: cuts.append(dur)
m=WhisperModel(model,device="cpu",compute_type="int8",cpu_threads=4)
res=[]
for s,t in zip(cuts,cuts[1:]):
    seg=a[int(s*sr):int(t*sr)]
    txt=" ".join(x.text.strip() for x in m.transcribe(seg,language="hi",beam_size=5,condition_on_previous_text=False)[0])
    print(f"{s:6.2f}-{t:6.2f} {txt}",flush=True); res.append({"start":s,"end":t,"text":txt})
json.dump(res,open(out,"w"),ensure_ascii=False,indent=1)
