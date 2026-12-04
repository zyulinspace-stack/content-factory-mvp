"""Agent-guided setup: persisted evidence, never a claim of background automation."""
import hashlib,json,re
from urllib.parse import urlsplit
import desk_services,buffer_api
SERVICES={
 'trendsee':{'name':'Trendsee','purpose':'Найти идеи по вашему продукту','url':'https://app.trendsee.io/search','methods':['browser'],'steps':'Войдите или зарегистрируйтесь → агент проверит поиск → добавит одну найденную идею в радар.'},
 'elevenlabs':{'name':'ElevenLabs','purpose':'Озвучить ваши сценарии','url':'https://elevenlabs.io/app/settings/api-keys','methods':['api'],'steps':'Создайте аккаунт → добавьте ключ и Voice ID ниже → проверьте доступ → согласуйте короткую платную пробу и прослушайте её.'},
 'buffer':{'name':'Buffer','purpose':'Публиковать в ваших аккаунтах','url':'https://publish.buffer.com/','methods':['browser','api'],'steps':'Войдите → подключите свои каналы → агент сверит аккаунты → подготовит черновик. Публикация проверяется только на отдельно одобренном ролике.'},
 'metricool':{'name':'Metricool','purpose':'Получать результаты публикаций','url':'https://app.metricool.com/','methods':['browser','api'],'steps':'Войдите → подключите свои соцсети → выберите браузер или API → агент перенесёт показатели и сверит их с кабинетом.'}}

def signature(service,method,brand,data):
 cfg=desk_services.read(data).get(service,{}) if method=='api' else {}
 if service=='buffer' and method=='api':cfg={'key':buffer_api.key(data)}
 return hashlib.sha256(json.dumps([method,brand.get('instagram'),brand.get('youtube'),cfg.get('key'),cfg.get('voice_id'),cfg.get('blog_id'),cfg.get('user_id')],sort_keys=True).encode()).hexdigest()

def record(data,brand,records,d,now):
 service=d.get('service');method=d.get('method');account=str(d.get('account','')).strip()
 if service not in SERVICES or method not in SERVICES[service]['methods']:raise ValueError('Выберите сервис и способ подключения')
 source=str(d.get('source_url',''));host=urlsplit(source).hostname or ''
 hosts={'trendsee':'trendsee.io','elevenlabs':'elevenlabs.io','buffer':'buffer.com','metricool':'metricool.com'}
 if urlsplit(source).scheme!='https' or not (host==hosts[service] or host.endswith('.'+hosts[service])) or urlsplit(source).query or urlsplit(source).username:raise ValueError('Укажите страницу сервиса без токенов и параметров')
 if not account or len(account)>120:raise ValueError('Укажите проверенный аккаунт или бренд')
 result=d.get('result');allowed=['access_checked','blocked','waiting']
 if result not in allowed:raise ValueError('Можно зафиксировать доступ, ожидание или препятствие; результат определяется по данным пульта')
 note=str(d.get('note','')).strip()
 if not 8<=len(note)<=600 or re.search(r'(sk-[\w-]{15,}|Bearer\s+\S+|(?:token|password|api.?key)\s*[:=])',note,re.I):raise ValueError('Кратко опишите проверку без паролей и ключей')
 records[service]={'method':method,'account':account,'source_url':source,'result':result,'note':note,'checked_at':now,'signature':signature(service,method,brand,data)}
 return records

def snapshot(data,brand,records,refs,metrics,snapshots,items,jobs):
 rows=[]
 for service,meta in SERVICES.items():
  rec=records.get(service,{})
  if rec and rec.get('signature')!=signature(service,rec.get('method'),brand,data):rec={}
  state=rec.get('result','not_started');detail=rec.get('note','Начните подключение с агентом.');method=rec.get('method',meta['methods'][0])
  cfg=desk_services.read(data).get(service,{})
  if service in ['elevenlabs','metricool'] and cfg.get('checked_at') and not rec:
   state='access_checked';method='api';detail=cfg.get('result','Доступ проверен')
  if method=='api' and state=='access_checked' and service in ['elevenlabs','metricool'] and not cfg.get('checked_at'):
   state='not_started';detail='Повторите проверку API: прежний доступ больше не подтверждён.'
  if service=='buffer' and not rec:
   bs=buffer_api.status(data)
   wanted=[(k,brand.get(k)) for k in ['instagram','youtube'] if brand.get(k)]
   if bs.get('checked_at') and wanted:
    try:
     for net,account in wanted:buffer_api.resolve_channel(data,net,account)
     state='access_checked';method='api';detail='API видит выбранные активные каналы; публикация ещё не проверена.'
    except ValueError:pass
  proven=False
  if state=='access_checked':
   if service=='trendsee':
    proven=bool(refs) and bool(rec)
    detail+=' '+('Идеи импортированы в радар.' if proven else 'Нужно найти и импортировать первую идею.')
   elif service=='metricool':
    proven=any(m.get('account')==brand.get(m.get('network','')) for m in metrics+snapshots)
    detail+=' '+('Данные импортированы; проверка значений — по отчёту агента.' if proven else 'Показатели ещё не получены. Пустой новый аккаунт — не ошибка.')
   elif service=='elevenlabs':
    proven=any(x.get('build',{}).get('state')=='complete' and x.get('build_voice_id')==cfg.get('voice_id') for x in items)
    detail+=' '+('Сборка завершалась; качество речи проверьте прослушиванием.' if proven else 'Синтез ещё не проверен. Короткую пробу согласуйте с агентом.')
   elif service=='buffer':
    proven=any(j.get('state')=='published' and 'buffer' in str(j.get('result','')).lower() for j in jobs)
    detail+=' '+('Есть квитанция публикации Buffer.' if proven else 'Нет подтверждённой публикации через Buffer.')
  rows.append({'id':service,**meta,'method':method,'state':state,'operation_checked':proven,'detail':detail,'evidence_by':'Агент / пользователь' if rec else 'API' if state=='access_checked' else '', 'checked_at':rec.get('checked_at') or cfg.get('checked_at')})
 return rows
