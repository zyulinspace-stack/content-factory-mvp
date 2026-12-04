import hashlib,json,unittest
from unittest.mock import patch
import test_workflow
import server as s
import buffer_api as b

class BufferFlow(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 approved=test_workflow.Workflow.approved
 queue=test_workflow.Workflow.queue
 def prepare(self):
  i=self.approved('live')
  with s.db() as c:
   x=s.item(c,i,'live');x['buffer_media']={'url':'https://cdn.example.com/video.mp4','sha256':x['media']['sha256']};s.save_item(c,x)
  s.action('approve',{'id':i},'live');self.queue(i,'live')
  return i,s.state('live')['jobs'][0]['id']
 def test_buffer_demo_blocked(self):
  with patch.object(b,'connect') as connect:
   with self.assertRaises(ValueError):s.action('buffer-connect',{},'demo')
   connect.assert_not_called()
 def test_key_not_in_state(self):
  b.save_key(s.DATA,'test-secret-key-123456789012345')
  self.assertEqual((s.DATA/'buffer-key').stat().st_mode&0o777,0o600)
  self.assertNotIn('test-secret',json.dumps(s.state('live')))
 def test_buffer_send_once_and_not_published(self):
  i,j=self.prepare()
  with patch.object(b,'resolve_channel',return_value={'id':'channel'}),patch.object(b,'verify_media'),patch.object(b,'create',return_value={'id':'post','channelId':'channel','status':'buffer'}) as create:
   s.buffer_send(j)
   with self.assertRaises(ValueError):s.buffer_send(j)
   self.assertEqual(create.call_count,1)
  row=next(x for x in s.state('live')['jobs'] if x['id']==j)
  self.assertEqual(row['state'],'provider_queued')
  with self.assertRaises(ValueError):s.action('save',{'id':i,'title':'Changed'},'live')
 def test_ambiguous_send_not_retried(self):
  i,j=self.prepare()
  with patch.object(b,'resolve_channel',return_value={'id':'channel'}),patch.object(b,'verify_media'),patch.object(b,'create',side_effect=ValueError('Timeout')) as create:
   with self.assertRaises(ValueError):s.buffer_send(j)
   with self.assertRaises(ValueError):s.buffer_send(j)
   self.assertEqual(create.call_count,1)
  self.assertEqual(next(x for x in s.state('live')['jobs'] if x['id']==j)['state'],'uncertain')
 def test_sync_requires_provider_sent_and_link(self):
  i,j=self.prepare()
  with s.db() as c:c.execute("UPDATE jobs SET state='provider_queued',result=? WHERE id=?",(json.dumps({'provider_id':'post','channel_id':'channel'}),j))
  with patch.object(b,'get_post',return_value={'id':'post','channelId':'channel','status':'buffer','externalLink':None}):s.buffer_sync()
  self.assertEqual(next(x for x in s.state('live')['jobs'] if x['id']==j)['state'],'provider_queued')
  network=next(x for x in s.state('live')['jobs'] if x['id']==j)['network']
  link='https://www.instagram.com/reel/test/' if network=='instagram' else 'https://youtube.com/shorts/test'
  with patch.object(b,'get_post',return_value={'id':'post','channelId':'channel','status':'sent','externalLink':link}):s.buffer_sync()
  self.assertEqual(next(x for x in s.state('live')['jobs'] if x['id']==j)['state'],'published')
