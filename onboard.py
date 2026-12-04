#!/usr/bin/env python3
"""Agent setup helper. No credentials in arguments, output or evidence files."""
import argparse,json,os
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
urlopen=build_opener(ProxyHandler({})).open
from urllib.error import HTTPError,URLError
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('command',choices=['status','record','check','ideas']);p.add_argument('value',nargs='?');a=p.parse_args()
base='http://127.0.0.1:'+os.getenv('FACTORY_PORT','8787')
try:
 if a.command=='status':
  with urlopen(base+'/api/state?mode=live',timeout=15) as r:s=json.load(r)
  print(json.dumps({'brand':s['brand'],'services':s['onboarding'],'ideas':len(s['references']),'metrics':len(s['metrics'])},ensure_ascii=False,indent=2))
 else:
  if not a.value:p.error('Нужен сервис или JSON-файл, см. ONBOARDING.md')
  if a.command=='check':
   if a.value not in ['elevenlabs','metricool','buffer']:p.error('Проверка API: elevenlabs, metricool или buffer')
   route='buffer-connect' if a.value=='buffer' else 'connection-test';body={'service':a.value}
  else:
   body=json.loads(Path(a.value).read_text());route='setup-evidence' if a.command=='record' else 'import-ideas'
   if a.command=='ideas' and isinstance(body,list):body={'rows':body}
  body['mode']='live'
  req=Request(base+'/api/'+route,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
  with urlopen(req,timeout=120) as r:print(r.read().decode())
except HTTPError as e:
 try:message=json.load(e).get('error','Ошибка проверки')
 except Exception:message='Ошибка проверки'
 raise SystemExit(message)
except URLError:raise SystemExit('Пульт не доступен. Сначала запустите python run.py; проверьте FACTORY_PORT и разрешение агента на доступ к localhost.')
