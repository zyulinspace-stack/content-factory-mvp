import unittest,tempfile
from pathlib import Path
import server as s
class EmptyInstall(unittest.TestCase):
 def test_clean_install_has_only_templates(self):
  old=s.DATA
  try:
   with tempfile.TemporaryDirectory() as tmp:
    s.DATA=Path(tmp);s.init()
    for mode in ['live','demo']:
     st=s.state(mode)
     for key in ['items','references','metrics','jobs','browser_snapshots','editorial_memory','trash']:self.assertFalse(st[key],key)
     self.assertFalse(st['brand']['instagram']);self.assertFalse(st['brand']['youtube'])
     self.assertEqual(len(st['templates']),5)
  finally:s.DATA=old
 def test_import_ideas_is_persistent_and_idempotent(self):
  old=s.DATA
  try:
   with tempfile.TemporaryDirectory() as tmp:
    s.DATA=Path(tmp);s.init()
    row={'title':'Своя идея','url':'https://example.org/video','summary':'Описание','factor':12,'views':1234}
    for _ in range(2):s.action('import-ideas',{'rows':[row]},'live')
    self.assertEqual(len(s.state('live')['references']),1)
    self.assertEqual(s.state('live')['references'][0]['factor'],12)
    self.assertFalse(s.state('demo')['references'])
  finally:s.DATA=old
