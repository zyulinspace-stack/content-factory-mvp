"""Local production worker. No remote machine; paid TTS only on explicit build."""
import os,sys,json,re,subprocess,hashlib,threading,shutil
import desk_services
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ENGINE=ROOT/'engine'
PYTHON=str(ROOT/'.venv/bin/python') if (ROOT/'.venv/bin/python').exists() else sys.executable
SOURCE=ROOT/'tts'

def worker(item_id,mode,run_dir):
 import server as s
 def update(state,message,**extra):
  with s.LOCK,s.db() as c:
   x=s.item(c,item_id,mode)
   x['build'].update(state=state,message=message,**extra);s.save_item(c,x)
 try:
  update('running','Озвучка ElevenLabs…')
  with s.db() as c:x=s.item(c,item_id,mode)
  script=x['script'];segments=re.split(r'(?<=[.!?])\s+',script.strip())
  if any(len(t.split())>30 for t in segments):raise ValueError('Сократите длинные предложения до 30 слов')
  (run_dir/'segments.json').write_text(json.dumps(segments,ensure_ascii=False))
  config=json.loads((SOURCE/'tts-config.json').read_text());config['voice_id']=json.loads((run_dir/'input.json').read_text()).get('build_voice_id') or config['voice_id']
  (run_dir/'tts-config.json').write_text(json.dumps(config))
  for name in ['synthesize.py','assemble_audio.py']:shutil.copy2(SOURCE/name,run_dir/name)
  synth=run_dir/'synthesize.py';code=synth.read_text();code=code.replace('import subprocess,','import os,subprocess,').replace("key=subprocess.run(","key=os.environ.get('ELEVENLABS_API_KEY') or subprocess.run(");code=code.replace(" if m.exists():return {'segment':i,'status':json.loads(m.read_text())['status']}", " if m.exists():\n  previous=json.loads(m.read_text())\n  if previous.get('status')=='complete' and (d/'voice.mp3').exists() and (d/'alignment.json').exists():return {'segment':i,'status':'complete'}\n  m.rename(d/('manifest-attempt-'+str(len(list(d.glob('manifest-attempt-*.json')))+1)+'.json'))")
  synth.write_text(code)
  voice_env=dict(os.environ);key=desk_services.read(s.DATA).get('elevenlabs',{}).get('key')
  if key:voice_env['ELEVENLABS_API_KEY']=key
  (run_dir/'build.py').write_text((ROOT/'render_info.py').read_text())
  with (run_dir/'build.log').open('a') as log:
   for step in ['synthesize.py','assemble_audio.py']:
    if step=='assemble_audio.py':
     missing=[str(i+1) for i in range(len(segments)) if not (run_dir/f'voice/seg-{i+1:02d}/manifest.json').exists() or json.loads((run_dir/f'voice/seg-{i+1:02d}/manifest.json').read_text()).get('status')!='complete']
     if missing:raise ValueError('ElevenLabs не завершил фразы '+', '.join(missing)+'. Готовая озвучка сохранена. Нажмите «Продолжить сборку».')
    subprocess.run([PYTHON,str(run_dir/step)],cwd=run_dir,env=voice_env,stdout=log,stderr=log,check=True,timeout=1800)
   manifests=[json.loads(p.read_text()) for p in sorted((run_dir/'voice').glob('seg-*/manifest.json'))]
   if len(manifests)!=len(segments) or any(m.get('status')!='complete' for m in manifests):
    raise ValueError('Не все фразы озвучены. Готовые фрагменты сохранены; нажмите «Продолжить сборку» для повторения только незавершённых.')
   with s.db() as c: brand=s.load(c,'brand:'+mode)
   variants={}
   for network,platform,label in [('instagram','ig','Instagram'),('youtube','yt','YouTube')]:
    env={**os.environ,'REEL_ENGINE':str(ENGINE),'REEL_PLATFORM':platform,'REEL_HANDLE':brand.get(network,'')}
    update('running','Собираю версию '+label+' — финальная карточка…',platform=network)
    out=run_dir/('final-'+network+'.mp4')
    subprocess.run([PYTHON,str(run_dir/'build.py'),str(out)],env=env,cwd=run_dir,stdout=log,stderr=log,check=True,timeout=1800)
    update('running','Проверяю видео '+label+'…')
    meta=s.probe(out)
    subprocess.run(['ffmpeg','-v','error','-i',str(out),'-f','null','-'],stdout=log,stderr=log,check=True,timeout=1800)
    name='build-'+run_dir.name+'-'+network+'.mp4';shutil.copy2(out,s.DATA/'media'/name)
    variants[network]={**meta,'file':name,'url':'/media/'+name,'platform':network}
   with s.LOCK,s.db() as c:
    cur=s.item(c,item_id,mode)
    if cur['script']!=script:raise ValueError('Сценарий изменился во время сборки; файл не прикреплён')
    cur.update(media=variants['youtube'],media_variants=variants,approval=None,status='review')
    cur['build'].update(state='complete',message='Обе версии готовы: Instagram и YouTube. Просмотрите финалы перед публикацией.',finished_at=s.now())
    s.save_item(c,cur);s.log(c,mode,'Две версии собраны',cur['title'])
 except Exception as e:update('failed','Сборка остановлена: '+str(e)[:300])

def start(item_id,mode):
 import server as s
 if mode!='live':raise ValueError('Платная сборка доступна только в рабочем режиме')
 with s.LOCK,s.db() as c:
  x=s.item(c,item_id,mode)
  if x.get('deleted_at'):raise ValueError('Сначала восстановите ролик из корзины')
  if x.get('build',{}).get('state')=='running':return {'ok':True,'already_running':True}
  if x['status'] in ['published','queued','dispatching','provider_queued','uncertain']:raise ValueError('Выпуск уже отправлен')
  if c.execute("SELECT 1 FROM jobs WHERE item_id=? AND state IN ('queued','dispatching','uncertain','provider_queued')",(item_id,)).fetchone():raise ValueError('Сначала завершите отправку текущей версии')
  errors=s.validate_editor(x)
  if errors:raise ValueError(' · '.join(errors))
  if x.get('template',{}).get('id') not in [None,'info']:raise ValueError('Автосборка MVP поддерживает инфо-шаблон')
  voice_id=desk_services.read(s.DATA).get('elevenlabs',{}).get('voice_id') or json.loads((SOURCE/'tts-config.json').read_text())['voice_id']
  if not voice_id:raise ValueError('Добавьте Voice ID в Подключениях ElevenLabs')
  previous=x.get('build',{}).get('run')
  run_dir=s.DATA/'builds'/(previous or s.uid())
  if (run_dir/'input.json').exists():
   prev=json.loads((run_dir/'input.json').read_text())
   if prev.get('script')!=x['script'] or prev.get('build_voice_id')!=voice_id:run_dir=s.DATA/'builds'/s.uid()
  x['build_voice_id']=voice_id
  run_dir.mkdir(parents=True,exist_ok=True)
  x.update(status='production',approval=None,build={'state':'running','message':'Подготовка сборки','run':run_dir.name,'started_at':s.now()},production={'stage':'voice'})
  (run_dir/'input.json').write_text(s.dumps(x));s.save_item(c,x)
 threading.Thread(target=worker,args=(item_id,mode,run_dir),daemon=True).start()
 return {'ok':True}
