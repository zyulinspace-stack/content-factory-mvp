import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
import onboarding as o
import desk_services as ds
import server as s
class Onboarding(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.data=Path(self.tmp.name);self.brand={'instagram':'@mine','youtube':'@tube'}
 def tearDown(self):self.tmp.cleanup()
 def snapshot(self,records=None,refs=None):return o.snapshot(self.data,self.brand,records or {},refs or [],[],[],[],[])
 def evidence(self,**kw):return {'service':'trendsee','method':'browser','account':'my-account','source_url':'https://app.trendsee.io/search','result':'access_checked','note':'Выдача по брифу действительно открыта',**kw}
 def test_empty_is_not_connected(self):
  self.assertTrue(all(r['state']=='not_started' and not r['operation_checked'] for r in self.snapshot()))
 def test_browser_access_is_distinct_from_import(self):
  records=o.record(self.data,self.brand,{},self.evidence(),'now')
  self.assertFalse(self.snapshot(records)[0]['operation_checked'])
  self.assertTrue(self.snapshot(records,[{'id':'one'}])[0]['operation_checked'])
 def test_changed_account_invalidates_browser_evidence(self):
  records=o.record(self.data,self.brand,{},self.evidence(),'now');self.brand['instagram']='@changed'
  self.assertEqual(self.snapshot(records)[0]['state'],'not_started')
 def test_cannot_assert_verified_or_store_secret_url(self):
  for update in [{'result':'verified'},{'source_url':'https://app.trendsee.io/?token=secret'},{'note':'api_key=secret-password'}]:
   with self.assertRaises(ValueError):o.record(self.data,self.brand,{},self.evidence(**update),'now')
 def test_failed_api_recheck_clears_previous_success(self):
  ds.save(self.data,'elevenlabs',{'key':'test-secret','voice_id':'voice'})
  cfg=ds.read(self.data);cfg['elevenlabs']['checked_at']='yesterday';(self.data/'connections-private.json').write_text(json.dumps(cfg))
  with patch('desk_services.urlopen',side_effect=OSError('offline')):
   with self.assertRaises(ValueError):ds.check(self.data,'elevenlabs')
  self.assertNotIn('checked_at',ds.read(self.data)['elevenlabs'])
 def test_elevenlabs_checks_voice_without_synthesis(self):
  ds.save(self.data,'elevenlabs',{'key':'test-secret','voice_id':'voice'})
  import io
  with patch('desk_services.urlopen',side_effect=[io.StringIO('{}'),io.StringIO('{"voice_id":"voice"}')]) as http:
   self.assertTrue(ds.check(self.data,'elevenlabs')['ok'])
   self.assertEqual(http.call_count,2)
   self.assertTrue(all(c.args[0].get_method()=='GET' for c in http.call_args_list))
  row=self.snapshot()[1];self.assertEqual(row['state'],'access_checked');self.assertFalse(row['operation_checked'])
 def test_key_never_in_public_status(self):
  ds.save(self.data,'elevenlabs',{'key':'test-secret','voice_id':'voice'})
  self.assertNotIn('test-secret',json.dumps(self.snapshot()))
 def test_evidence_survives_restart_and_is_live_only(self):
  old=s.DATA
  try:
   s.DATA=self.data;s.init()
   s.action('setup-evidence',self.evidence(),'live');s.init()
   self.assertEqual(s.state('live')['onboarding'][0]['state'],'access_checked')
   with self.assertRaises(ValueError):s.action('setup-evidence',self.evidence(),'demo')
  finally:s.DATA=old
 def test_buffer_recheck_clears_cached_channels(self):
  import buffer_api as b
  (self.data/'buffer-status.json').write_text('{"checked_at":"yesterday","channels":[{"id":"old"}]}')
  with patch('buffer_api.query',side_effect=ValueError('offline')):
   with self.assertRaises(ValueError):b.connect(self.data)
  self.assertFalse(b.status(self.data)['checked_at']);self.assertEqual(b.status(self.data)['channels'],[])
