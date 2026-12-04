import unittest
import test_workflow
import server as s
class Trash(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 def test_restore_keeps_script_and_media(self):
  with s.db() as c:before=s.item(c,'live-month','live')
  s.action('delete-item',{'id':'live-month'},'live')
  self.assertNotIn('live-month',[x['id'] for x in s.state('live')['items']])
  self.assertIn('live-month',[x['id'] for x in s.state('live')['trash']])
  s.action('restore-item',{'id':'live-month'},'live')
  with s.db() as c:after=s.item(c,'live-month','live')
  self.assertEqual(before['script'],after['script']);self.assertEqual(before.get('media'),after.get('media'))
 def test_running_and_published_protected(self):
  for change in [{'build':{'state':'running'}},{'build':{},'status':'published'}]:
   with s.db() as c:
    x=s.item(c,'live-month','live');x.update(change);s.save_item(c,x)
   with self.assertRaises(ValueError):s.action('delete-item',{'id':'live-month'},'live')
 def test_modes_isolated(self):
  with self.assertRaises(ValueError):s.action('delete-item',{'id':'live-month'},'demo')
