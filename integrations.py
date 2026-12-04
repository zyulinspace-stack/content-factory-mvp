"""Local workstation only. Never contacts Mac mini or Metricool."""
import json,os,shutil
from datetime import datetime,timezone

def checked(status,detail):return {'status':status,'detail':detail,'checked_at':datetime.now(timezone.utc).isoformat()}
def probe():
 return {'local':checked('Работает','Производство и база находятся на этом Mac. Удалённых исполнителей нет.'),
 'render':checked('Доступен' if shutil.which('ffmpeg') and shutil.which('ffprobe') else 'Требует настройки','Локальный ffmpeg/ffprobe; запуск шаблонов из пульта ещё не подключён.'),
 'ai':checked('Настроен, не проверен' if os.getenv('FACTORY_LLM_URL') and os.getenv('FACTORY_LLM_MODEL') else 'Нужна модель','Редакторская память передаётся адаптировщику вместе с брифом. Без модели автоматических рекомендаций нет.'),
 'elevenlabs':checked('Нужна проверка на этом Mac','Единственный сервис озвучки. Статусы с Mac mini больше не используются.'),
 'trendsee':checked('Сохранённая подборка','Референсы от 02.12.2026. Автоматический сбор пока не подключён.')}
def snapshot(data,metrics,mode):
 if mode=='demo':return {'mode':'demo','services':{},'latest_import':None}
 latest=max(metrics,key=lambda x:x.get('as_of',''),default=None)
 return {'mode':mode,'services':probe(),'latest_import':None if latest is None else {k:latest.get(k) for k in ['as_of','source','account','window']}}
def save_checks(data):
 out=probe();(data/'integration-status.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));return out
