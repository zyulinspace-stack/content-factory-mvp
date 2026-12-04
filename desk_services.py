"""Local connection settings and evidence-based editorial reports."""
import json,os,statistics
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.parse import urlencode,quote
from urllib.error import HTTPError

def read(data):
 p=data/'connections-private.json'
 return json.loads(p.read_text()) if p.exists() else {}
def save(data,service,values):
 allowed={'metricool':{'key','user_id','blog_id'},'elevenlabs':{'key','voice_id'},'publisher':{'method'}}
 if service not in allowed:raise ValueError('Неизвестное подключение')
 cfg=read(data);old=cfg.get(service,{})
 for k,v in values.items():
  if k not in allowed[service]:continue
  v=str(v).strip()
  if k=='key' and not v:continue
  if k in ['user_id','blog_id'] and v and not v.isdigit():raise ValueError('ID должен содержать только цифры')
  if k=='method' and v not in ['browser','buffer']:raise ValueError('Неизвестный издатель')
  old[k]=v
 old.pop('checked_at',None);old.pop('result',None);cfg[service]=old
 p=data/'connections-private.json';fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
 with os.fdopen(fd,'w') as f:json.dump(cfg,f,ensure_ascii=False)
 os.chmod(p,0o600)
 return public(data)
def public(data):
 cfg=read(data)
 return {k:{**{a:b for a,b in v.items() if a!='key'},'has_key':bool(v.get('key'))} for k,v in cfg.items()}
def check(data,service):
 cfg=read(data);v=cfg.get(service,{})
 v.pop('checked_at',None);v.pop('result',None)
 if service in cfg:
  path=data/'connections-private.json';path.write_text(json.dumps(cfg,ensure_ascii=False));os.chmod(path,0o600)
 if not v.get('key'):raise ValueError('Сначала сохраните API-ключ')
 if service=='elevenlabs':url='https://api.elevenlabs.io/v1/user';headers={'xi-api-key':v['key']}
 elif service=='metricool':
  if not v.get('user_id') or not v.get('blog_id'):raise ValueError('Нужны userId и blogId')
  url='https://app.metricool.com/api/admin/simpleProfiles?'+urlencode({'userId':v['user_id'],'blogId':v['blog_id']});headers={'X-Mc-Auth':v['key']}
 else:raise ValueError('Нет проверки этого сервиса')
 try:
  with urlopen(Request(url,headers=headers),timeout=20) as r:payload=json.load(r)
  result='Доступ к аккаунту подтверждён'
  if service=='elevenlabs':
   if not v.get('voice_id'):raise ValueError('Ключ работает. Добавьте Voice ID и повторите проверку.')
   voice_url='https://api.elevenlabs.io/v1/voices/'+quote(v['voice_id'],safe='')
   with urlopen(Request(voice_url,headers=headers),timeout=20) as r:voice=json.load(r)
   if voice.get('voice_id')!=v['voice_id']:raise ValueError('Выбранный голос не подтверждён')
   result='Ключ и выбранный голос доступны. Синтез и качество речи ещё не проверены.'
  if service=='metricool':
   rows=payload.get('data',payload.get('profiles',[])) if isinstance(payload,dict) else payload
   if not isinstance(rows,list) or not any(str(x.get('id'))==v['blog_id'] for x in rows):raise ValueError('API ответил, но выбранный бренд не найден')
 except HTTPError as e:raise ValueError('Сервис отклонил запрос: HTTP '+str(e.code)+'. Проверьте ключ, права и тариф.') from None
 except (ValueError,):raise
 except Exception:raise ValueError('Сервис не ответил. Ключ сохранён, доступ не подтверждён.') from None
 v.update(checked_at=datetime.now(timezone.utc).isoformat(),result=result);cfg[service]=v
 p=data/'connections-private.json';p.write_text(json.dumps(cfg,ensure_ascii=False));os.chmod(p,0o600)
 return {'ok':True,'result':result}

def report(metrics,brand):
 latest={}
 for m in sorted(metrics,key=lambda x:x.get('as_of','')):
  if m.get('window')=='lifetime':latest[(m['network'],m['post_id'])]=m
 rows=list(latest.values());groups={};ranked=[]
 for row in rows:row['title']=row.get('title','').strip() or 'Ролик '+row['post_id']
 for m in rows:
  try:age=(datetime.fromisoformat(m['as_of'].replace('Z','+00:00'))-datetime.fromisoformat(m['published_at'].replace('Z','+00:00'))).total_seconds()/86400
  except (AttributeError,TypeError,KeyError,ValueError):age=None
  bucket='новый' if age is not None and age<3 else '3–7 дней' if age is not None and age<7 else '7–30 дней' if age is not None and age<=30 else 'старше 30 дней' if age is not None else 'возраст неизвестен'
  r={**m,'age_bucket':bucket,'save_rate':round(100*m['saves']/m['views'],2) if m.get('views') and m.get('saves') is not None else None};ranked.append(r)
  if bucket not in ['новый','возраст неизвестен'] and isinstance(m.get('views'),int):groups.setdefault((m['network'],bucket),[]).append(m['views'])
 for r in ranked:
  pool=groups.get((r['network'],r['age_bucket']),[]);base=statistics.median(pool) if len(pool)>=5 else None
  r['baseline']=base;r['relative_views']=round(r['views']/base,2) if base and r.get('views') is not None else None
  r['verdict']='Рано оценивать' if r['age_bucket']=='новый' else 'Мало данных для сравнения' if base is None else 'Выше обычного' if r['relative_views']>=2 else 'Ниже обычного' if r['relative_views']<0.5 else 'Обычный диапазон'
 ranked.sort(key=lambda r:r.get('views') or 0,reverse=True)
 enough=[r for r in ranked if (r.get('views') or 0)>=100 and r.get('save_rate') is not None]
 ideas=[]
 if enough:
  top=max(enough,key=lambda r:r['save_rate']);ideas.append({'title':'Проверить продолжение полезной темы','evidence':f"{top['title']}: {top['saves']} сохранений при {top['views']} просмотрах ({top['save_rate']}%).",'action':'Сделать продолжение с одним новым практическим примером; сравнить сохранения на 100 просмотров через 72 часа.','url':top.get('url')})
 winners=[r for r in ranked if (r.get('relative_views') or 0)>=2]
 if winners:
  w=winners[0];ideas.append({'title':'Разобрать хук сильного ролика','evidence':f"{w['title']}: {w['views']} просмотров, {w['relative_views']}× к медиане той же площадки и возрастной группы {w['age_bucket']}.",'action':'Посмотреть первые три секунды и проверить такой же тип хука на другой теме. Причина успеха пока не доказана.','url':w.get('url')})
 ideas.append({'title':'Собирать одинаковые контрольные точки','evidence':'Накопительные просмотры зависят от возраста ролика. Это ориентир, а не доказательство удачного формата.','action':'Снимать каждый выпуск через 24 часа, 72 часа и 7 дней. Отдельно фиксировать удержание, сохранения и переходы.'})
 return {'at':datetime.now(timezone.utc).isoformat(),'kind':'rules','brand':brand['name'],'rows':ranked,'recommendations':ideas,'summary':f'Доступно {len(rows)} публикаций. Рекомендации рассчитаны по данным; это проверяемые гипотезы, не выводы о причинах успеха.','latest_data':max((x.get('as_of','') for x in rows),default=None)}
