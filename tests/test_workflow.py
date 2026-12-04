import unittest,tempfile,sys,json,hashlib
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as s
class Workflow(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=s.DATA;s.DATA=Path(self.tmp.name);s.init()
  self.old_brand=s.BRAND
  s.BRAND={**s.BRAND,**s.CHANNELS,'product':'Тестовый продукт','audience':'Тестовая аудитория'}
  self.old_refs,self.old_script,self.old_scenes=s.REFERENCES,s.SCRIPT,s.SCENES
  s.SCRIPT='Это учебный текст для автоматической проверки. '*15;s.SCENES='Тестовый монтаж'
  s.REFERENCES=[{'id':rid,'title':'Тестовая идея','summary':'Тестовое описание','url':'https://example.org/'+rid,'author':'test','date':'2026-01-01','factor':10,'views':100,'format':'test','verified':False} for rid in ['content-month','blender']]
  with s.db() as c:
   for mode in ['live','demo']:
    s.put(c,'brand:'+mode,{**s.BRAND,**s.CHANNELS})
    s.save_item(c,{'id':mode+'-month','mode':mode,'title':'Тестовый выпуск','reference_id':'content-month','script':s.SCRIPT,'scenes':s.SCENES,'caption':'Тестовое описание','cta':'Подписаться','status':'review','source_checked':False,'product_checked':False,'facts_checked':False,'approval':None,'media':None,'created':s.now()})
 def tearDown(self):s.DATA=self.old;s.BRAND=self.old_brand;s.REFERENCES,s.SCRIPT,s.SCENES=self.old_refs,self.old_script,self.old_scenes;self.tmp.cleanup()
 def approved(self,mode='demo'):
  i=mode+'-month';s.action('save',{'id':i,'source_checked':True,'product_checked':True,'facts_checked':True},mode)
  if mode=='demo':s.action('sample-media',{'id':i},mode)
  else:
   p=s.DATA/'media'/'123456abcdef.mp4';p.write_bytes(b'test-media')
   with s.db() as c:
    x=s.item(c,i,mode);x['media']={'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};s.save_item(c,x)
  s.action('approve',{'id':i},mode);return i
 def queue(self,i,mode='demo'):
  s.action('schedule',{'id':i,'networks':['instagram','youtube'],'due':(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat()},mode)
 def test_editor_requires_checks(self):
  with self.assertRaises(ValueError):s.action('approve',{'id':'demo-month'},'demo')
 def test_edit_invalidates_approval_and_queue(self):
  i=self.approved();self.queue(i);s.action('save',{'id':i,'script':s.SCRIPT+' Новая версия.'},'demo')
  st=s.state('demo');self.assertIsNone(st['items'][0]['approval']);self.assertTrue(all(x['state']=='cancelled' for x in st['jobs']))
 def test_schedule_idempotency_and_separation(self):
  i=self.approved();self.queue(i);self.queue(i);self.assertEqual(len(s.state('demo')['jobs']),2);self.assertFalse(s.state('live')['jobs'])
 def test_demo_tick_never_marks_published(self):
  i=self.approved();self.queue(i)
  with s.db() as c:c.execute("UPDATE jobs SET due='2020-01-01T00:00:00+00:00'")
  s.tick();self.assertEqual({j['state'] for j in s.state('demo')['jobs']},{'simulated'})
 def test_brand_change_invalidates(self):
  i=self.approved();self.queue(i);s.action('brand',{**s.BRAND,'product':'Другой продукт'},'demo')
  with self.assertRaises(ValueError):self.queue(i)
 def test_live_claim_is_once_and_receipt_checked(self):
  i=self.approved('live');self.queue(i,'live')
  with s.db() as c:c.execute("UPDATE jobs SET due='2020-01-01T00:00:00+00:00'")
  one=s.bridge('claim',{})['job'];two=s.bridge('claim',{})['job'];self.assertNotEqual(one['id'],two['id']);self.assertIsNone(s.bridge('claim',{})['job'])
  with self.assertRaises(ValueError):s.bridge('receipt',{'job_id':one['id'],'status':'published','url':'https://example.com','provider_id':'1','account':one['account']})
  url='https://www.instagram.com/reel/test/' if one['network']=='instagram' else 'https://youtube.com/shorts/test'
  s.bridge('receipt',{'job_id':one['id'],'status':'published','url':url,'provider_id':'1','account':one['account']})
  self.assertEqual(s.state('live')['jobs'][0]['state'],'published')
 def test_changed_file_cannot_be_claimed(self):
  i=self.approved('live');self.queue(i,'live');(s.DATA/'media'/'123456abcdef.mp4').write_bytes(b'changed')
  with s.db() as c:c.execute("UPDATE jobs SET due='2020-01-01T00:00:00+00:00'")
  with self.assertRaises(ValueError):s.bridge('claim',{})
 def test_metrics_dedup_null_and_wrong_account(self):
  r={'network':'instagram','account':s.CHANNELS['instagram'],'post_id':'1','as_of':s.now(),'window':'72h','source':'test','views':123,'saves':None}
  s.action('metrics',{'rows':[r,r]},'live');self.assertEqual(len(s.state('live')['metrics']),1);self.assertIsNone(s.state('live')['metrics'][0]['saves'])
  with self.assertRaises(ValueError):s.action('metrics',{'rows':[{**r,'account':'@wrong'}]},'live')
 def test_template_change_cancels_queue_and_removes_media(self):
  i=self.approved();self.queue(i)
  s.action('set-template',{'id':i,'template_id':'info'},'demo')
  with s.db() as c:x=s.item(c,i,'demo')
  self.assertIsNone(x['approval']);self.assertIsNone(x['media']);self.assertEqual(x['template']['id'],'info')
  self.assertEqual(x['script'],s.SCRIPT)
  self.assertTrue(all(j['state']=='cancelled' for j in s.state('demo')['jobs']))
 def test_template_draft_never_inherits_sample_video(self):
  r=s.action('create-from-template',{'template_id':'king'},'demo')
  with s.db() as c:x=s.item(c,r['id'],'demo')
  self.assertIsNone(x['media']);self.assertEqual(x['script'],'');self.assertEqual(x['template']['id'],'king')
  with self.assertRaises(ValueError):s.action('approve',{'id':r['id']},'demo')
 def test_persistence(self):
  s.action('save',{'id':'demo-month','title':'Сохранённый сценарий'},'demo');s.init();self.assertEqual(s.state('demo')['items'][0]['title'],'Сохранённый сценарий')
 def test_unfilled_scaffold_cannot_approve(self):
  i=s.action('adapt',{'reference_id':'blender'},'demo')['id'];s.action('save',{'id':i,'source_checked':True,'facts_checked':True,'product_checked':True},'demo')
  with self.assertRaises(ValueError):s.action('approve',{'id':i},'demo')
if __name__=='__main__':unittest.main()
