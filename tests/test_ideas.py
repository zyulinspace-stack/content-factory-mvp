import unittest
import test_workflow
import server as s
class Ideas(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 def test_triage_restore_and_mode_isolation(self):
  for v in ['deferred','rejected','inbox']:
   s.action('idea-decision',{'reference_id':'blender','verdict':v},'live')
   self.assertEqual(s.state('live')['idea_states']['blender']['status'],v)
  self.assertNotIn('blender',s.state('demo')['idea_states'])
  self.assertEqual(len(s.state('live')['items']),1)
 def test_accept_is_idempotent_and_preserves_script(self):
  a=s.action('idea-decision',{'reference_id':'blender','verdict':'accepted'},'live')
  b=s.action('idea-decision',{'reference_id':'blender','verdict':'accepted'},'live')
  self.assertEqual(a['id'],b['id'])
  self.assertEqual(len(s.state('live')['items']),2)
  with self.assertRaises(ValueError):s.action('idea-decision',{'reference_id':'blender','verdict':'rejected'},'live')
  old=s.action('idea-decision',{'reference_id':'content-month','verdict':'accepted'},'live')
  self.assertEqual(old['id'],'live-month')
  self.assertEqual(next(x for x in s.state('live')['items'] if x['id']=='live-month')['script'],s.SCRIPT)
