import unittest
from unittest.mock import patch
import test_workflow
import server as s
import adaptation as a
class Inline:
 def __init__(self,target,**kw):self.target=target
 def start(self):self.target()
class Adaptation(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 def prepare(self):return s.action('idea-decision',{'reference_id':'blender','verdict':'accepted'},'live')['id']
 def result(self):return {k:('Готовый текст ' * 35 if k=='script' else 'Готовое поле') for k in a.FIELDS}
 def test_brand_reference_and_same_card(self):
  ident=self.prepare()
  with patch.object(a,'generate',return_value=self.result()) as gen,patch.object(a.threading,'Thread',Inline):a.start(ident,'live')
  x=next(x for x in s.state('live')['items'] if x['id']==ident)
  self.assertEqual(x['adaptation']['state'],'done');self.assertEqual(x['script'],self.result()['script']);self.assertFalse(x['source_checked']);self.assertIsNone(x['approval'])
  self.assertEqual(gen.call_args.args[0]['product'],s.state('live')['brand']['product']);self.assertEqual(gen.call_args.args[1]['id'],'blender')
  self.assertEqual(len([x for x in s.state('live')['items'] if x.get('reference_id')=='blender']),1)
 def test_failure_preserves_draft(self):
  ident=self.prepare()
  with patch.object(a,'generate',side_effect=ValueError('Нет сети')),patch.object(a.threading,'Thread',Inline):a.start(ident,'live')
  x=next(x for x in s.state('live')['items'] if x['id']==ident)
  self.assertEqual(x['script'],'');self.assertEqual(x['adaptation']['error'],'Нет сети')
 def test_concurrent_edit_not_overwritten(self):
  ident=self.prepare()
  def generate(*args):
   with s.LOCK,s.db() as c:
    x=s.item(c,ident,'live');x['script']='Моя новая правка';s.save_item(c,x)
   return self.result()
  with patch.object(a,'generate',side_effect=generate),patch.object(a.threading,'Thread',Inline):a.start(ident,'live')
  x=next(x for x in s.state('live')['items'] if x['id']==ident)
  self.assertEqual(x['script'],'Моя новая правка');self.assertEqual(x['adaptation']['state'],'failed')
