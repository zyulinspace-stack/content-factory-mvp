import unittest,json,stat
from unittest.mock import patch
import test_workflow
import desk_services as d
import server as s
class Services(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 def test_secrets_never_in_state_and_demo_cannot_save(self):
  s.action('connection-save',{'service':'elevenlabs','values':{'key':'test-secret','voice_id':'voice'}},'live')
  self.assertNotIn('test-secret',json.dumps(s.state('live')))
  self.assertEqual(stat.S_IMODE((s.DATA/'connections-private.json').stat().st_mode),0o600)
  with self.assertRaises(ValueError):s.action('connection-save',{'service':'elevenlabs','values':{'key':'other'}},'demo')
  s.action('connection-save',{'service':'elevenlabs','values':{'key':'','voice_id':'new'}},'live')
  self.assertEqual(d.read(s.DATA)['elevenlabs']['key'],'test-secret')
 def test_report_new_unknown_and_comparable(self):
  base=dict(network='instagram',window='lifetime',title='Test',as_of='2026-12-03T12:00:00+00:00',published_at='2026-11-20T12:00:00+00:00',saves=None,views=100)
  rows=[dict(base,post_id=str(i)) for i in range(5)]
  rows+=[dict(base,post_id='winner',views=500),dict(base,post_id='new',published_at='2026-12-03T11:00:00+00:00',views=0),dict(base,post_id='unknown',published_at=None)]
  result=d.report(rows,s.BRAND);r={x['post_id']:x for x in result['rows']}
  self.assertEqual(r['winner']['relative_views'],5)
  self.assertEqual(r['new']['verdict'],'Рано оценивать')
  self.assertIsNone(r['unknown']['relative_views']);self.assertIsNone(r['winner']['save_rate'])
