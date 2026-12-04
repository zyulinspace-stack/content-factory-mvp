import os,subprocess,urllib.request,urllib.error,json,hashlib,base64,concurrent.futures
from pathlib import Path
R=Path(__file__).resolve().parent
config=json.loads((R/'tts-config.json').read_text())
key=os.environ.get('ELEVENLABS_API_KEY','')
if not key:raise RuntimeError('Добавьте ключ ElevenLabs в Подключениях')
segments=json.loads((R/'segments.json').read_text())
def run(i):
 d=R/f'voice/seg-{i+1:02d}';d.mkdir(parents=True,exist_ok=True);m=d/'manifest.json'
 if m.exists():return {'segment':i,'status':json.loads(m.read_text())['status']}
 payload={'text':segments[i],'model_id':config['model_id'],'language_code':'ru','voice_settings':config['voice_settings']}
 rec={'status':'pending','voice_id':config['voice_id'],'payload':payload}
 with m.open('x') as f:json.dump(rec,f,ensure_ascii=False,indent=2)
 try:
  req=urllib.request.Request('https://api.elevenlabs.io/v1/text-to-speech/'+config['voice_id']+'/with-timestamps',data=json.dumps(payload).encode(),headers={'xi-api-key':key,'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=120) as response:data=json.load(response)
  audio=base64.b64decode(data['audio_base64']);(d/'voice.mp3').write_bytes(audio)
  (d/'alignment.json').write_text(json.dumps(data.get('normalized_alignment') or data['alignment'],ensure_ascii=False,indent=2))
  rec.update(status='complete',audio_sha256=hashlib.sha256(audio).hexdigest())
 except urllib.error.HTTPError as e:rec.update(status='failed',http=e.code,detail=e.read().decode()[:500])
 except Exception as e:rec.update(status='uncertain',error_type=type(e).__name__)
 m.write_text(json.dumps(rec,ensure_ascii=False,indent=2));return {'segment':i,'status':rec['status']}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as p:
 for x in p.map(run,range(len(segments))):print(json.dumps(x),flush=True)
