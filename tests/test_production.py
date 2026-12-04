import unittest
from unittest.mock import patch
import test_workflow
import server as s
import production
class Production(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 approved=test_workflow.Workflow.approved
 def test_demo_build_cannot_charge(self):
  with patch('production.threading.Thread') as thread:
   with self.assertRaises(ValueError):production.start('demo-month','demo')
   thread.assert_not_called()
 def test_running_build_is_idempotent(self):
  self.approved('live')
  s.desk_services.save(s.DATA,'elevenlabs',{'voice_id':'test-voice'})
  with patch('production.threading.Thread') as thread:
   production.start('live-month','live')
   self.assertTrue(production.start('live-month','live')['already_running'])
   self.assertEqual(thread.call_count,1)
 def test_publish_requires_current_approval_and_deduplicates(self):
  i=self.approved('live')
  s.action('publish-request',{'id':i},'live')
  self.assertTrue(s.action('publish-request',{'id':i},'live')['already_requested'])
  s.action('save',{'id':i,'script':s.SCRIPT+' Другая версия.'},'live')
  with self.assertRaises(ValueError):s.action('publish-request',{'id':i},'live')
 def test_worker_persists_failure(self):
  i=self.approved('live')
  run=s.DATA/'builds'/'abcdef123456';run.mkdir(parents=True)
  with s.db() as c:
   x=s.item(c,i,'live');x['build']={'state':'running'};s.save_item(c,x)
  with patch('production.shutil.copy2',side_effect=RuntimeError('test failure')):
   production.worker(i,'live',run)
  with s.db() as c:self.assertEqual(s.item(c,i,'live')['build']['state'],'failed')
 def test_worker_builds_two_variants_with_brand_handles(self):
  import json
  i=self.approved('live');run=s.DATA/'builds'/'abcdef123456';run.mkdir(parents=True)
  with s.db() as c:
   x=s.item(c,i,'live');x['build']={'state':'running'};s.save_item(c,x)
  (run/'input.json').write_text(json.dumps(x))
  rendered=[]
  def execute(args,**kwargs):
   from pathlib import Path
   if str(args[1]).endswith('synthesize.py'):
    segments=json.loads((run/'segments.json').read_text())
    for n in range(len(segments)):
     folder=run/f'voice/seg-{n+1:02d}';folder.mkdir(parents=True)
     (folder/'manifest.json').write_text('{"status":"complete"}')
   elif str(args[1]).endswith('build.py'):
    Path(args[2]).write_bytes(b'video');rendered.append(kwargs['env'])
  with patch('production.subprocess.run',side_effect=execute),patch('server.probe',return_value={'duration':40,'sha256':'test'}):production.worker(i,'live',run)
  with s.db() as c:x=s.item(c,i,'live')
  self.assertEqual(x['build']['state'],'complete')
  self.assertEqual(set(x['media_variants']),{'instagram','youtube'})
  self.assertEqual([e['REEL_HANDLE'] for e in rendered],[s.CHANNELS['instagram'],s.CHANNELS['youtube']])
 def test_bridge_selects_platform_variant(self):
  import hashlib
  i=self.approved('live')
  with s.db() as c:
   x=s.item(c,i,'live');variants={}
   for net in ['instagram','youtube']:
    f=s.DATA/'media'/('test-'+net+'.mp4');f.write_bytes(net.encode())
    variants[net]={'file':f.name,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
   x['media_variants']=variants;s.save_item(c,x)
  s.action('approve',{'id':i},'live')
  for net in ['instagram','youtube']:s.action('publish-request',{'id':i,'network':net},'live')
  for n in range(2):
   job=s.bridge('claim',{})['job']
   self.assertTrue(job['media_path'].endswith('test-'+job['network']+'.mp4'))

 def test_restart_marks_interrupted_build_as_resumable(self):
  with s.db() as c:
   x=s.item(c,'live-month','live');x['build']={'state':'running','run':'abcdef123456'};s.save_item(c,x)
  s.recover_interrupted()
  with s.db() as c:x=s.item(c,'live-month','live')
  self.assertEqual(x['build']['state'],'failed')
  self.assertEqual(x['build']['run'],'abcdef123456')
