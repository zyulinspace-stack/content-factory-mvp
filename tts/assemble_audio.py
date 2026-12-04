import json,re,subprocess,wave,hashlib,math,array
from pathlib import Path
R=Path(__file__).resolve().parent;out=R
chunks=[];words=[];segments=[];offset=0
texts=json.loads((R/'segments.json').read_text());pauses=[.18]*len(texts)
for i,text in enumerate(texts):
 d=R/f'voice/seg-{i+1:02d}'
 assert json.loads((d/'manifest.json').read_text())['status']=='complete'
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(d/'voice.mp3'),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(d/'voice.wav')],check=True)
 with wave.open(str(d/'voice.wav')) as w:pcm=w.readframes(w.getnframes());duration=w.getnframes()/48000
 assert duration<=15, f'Segment too long: {duration}'
 a=json.loads((d/'alignment.json').read_text());joined=''.join(a['characters'])
 for m in re.finditer(r'\S+',joined):
  s=a['character_start_times_seconds'][m.start()];e=a['character_end_times_seconds'][m.end()-1]
  token=m.group().replace('\u0301','')
  if e>s:words.append({'w':token,'s':offset+s,'e':offset+e})
 segments.append({'i':i,'start':offset,'end':offset+duration,'text':text.replace('\u0301','')})
 chunks.append(pcm);chunks.append(b'\0\0'*round(pauses[i]*48000));offset+=duration+pauses[i]
assert offset<=60,offset
pcm=b''.join(chunks)
with wave.open(str(out/'voice.wav'),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(pcm)
a=array.array('h',pcm);env=[]
for i in range(0,len(a),2000):
 c=a[i:i+2000];r=math.sqrt(sum(v*v for v in c)/len(c))/32768;env.append(min(1,max(0,(r-.006)*16)))
captions=[]
for seg in segments:
 ws=[w for w in words if seg['start']<=w['s']<seg['end']];buf=[]
 for w in ws:
  buf.append(w)
  if len(buf)>=4 or w['w'].endswith(('.', '!', '?', ':')):
   captions.append({'s':buf[0]['s'],'e':buf[-1]['e'],'text':' '.join(x['w'] for x in buf)});buf=[]
 if buf:captions.append({'s':buf[0]['s'],'e':buf[-1]['e'],'text':' '.join(x['w'] for x in buf)})
data={'duration':offset,'frames':math.ceil(offset*24),'segments':segments,'words':words,'captions':captions,'envelope':env,'audio_sha256':hashlib.sha256((out/'voice.wav').read_bytes()).hexdigest(),'timing_source':'ElevenLabs normalized character alignment, PCM offsets, no time stretching'}
(R/'timeline.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));(R/'words.json').write_text(json.dumps(words,ensure_ascii=False,indent=2));print(json.dumps({'duration':offset,'segments':segments},ensure_ascii=False))
