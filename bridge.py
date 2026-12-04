#!/usr/bin/env python3
"""Local content-factory agent bridge client. Never publishes by itself."""
import argparse,json,os
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
urlopen=build_opener(ProxyHandler({})).open
p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['hello','claim','receipt','metrics']);p.add_argument('file',nargs='?');a=p.parse_args()
root=Path(__file__).resolve().parent;data=Path(os.getenv('FACTORY_DATA_DIR',root/'data'))
body={'name':'Content Factory Agent'} if a.command=='hello' else {}
if a.command in ['receipt','metrics']:
 if not a.file:p.error('Нужен JSON-файл')
 body=json.loads(Path(a.file).read_text())
 if a.command=='metrics' and isinstance(body,list):body={'rows':body}
try:
 token=(data/'bridge-token').read_text().strip()
 req=Request('http://127.0.0.1:'+os.getenv('FACTORY_PORT','8787')+'/api/bridge/'+a.command,data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
 with urlopen(req,timeout=20) as r:print(r.read().decode())
except Exception as e:raise SystemExit('Мост не выполнил команду: '+str(e))
