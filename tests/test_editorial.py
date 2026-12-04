import unittest
from unittest.mock import patch
import test_workflow
import server as s
import buffer_api as b
import integrations

class Editorial(unittest.TestCase):
 setUp=test_workflow.Workflow.setUp
 tearDown=test_workflow.Workflow.tearDown
 approved=test_workflow.Workflow.approved
 def test_decision_requires_reason_and_checks(self):
  with self.assertRaises(ValueError):s.action('editorial-decision',{'id':'live-month','verdict':'produce','reason':'Хороший хук для нашей аудитории'},'live')
  self.approved('live')
  with self.assertRaises(ValueError):s.action('editorial-decision',{'id':'live-month','verdict':'produce','reason':''},'live')
 def test_decision_persists_separately_from_approval(self):
  self.approved('live');s.action('editorial-decision',{'id':'live-month','verdict':'produce','reason':'Конкретная задача аудитории и проверенный пример'},'live')
  st=s.state('live');x=next(x for x in st['items'] if x['id']=='live-month')
  self.assertEqual(x['status'],'production');self.assertIsNone(x['approval']);self.assertEqual(len(st['editorial_memory']),1)
  self.assertFalse(s.state('demo')['editorial_memory'])
  s.action('production-stage',{'id':x['id'],'stage':'voice'},'live')
  self.assertEqual(next(x for x in s.state('live')['items'] if x['id']=='live-month')['production']['stage'],'voice')
 def test_no_remote_services_in_local_checks(self):
  self.assertFalse({'hermes','metricool'} & set(integrations.probe()))
 def test_metrics_preserve_nulls_and_provider_date(self):
  ch={'id':'channel','organizationId':'org','service':'instagram'}
  page={'posts':{'edges':[{'node':{'id':'p','text':'test','channelId':'channel','sentAt':'2026-12-01T00:00:00Z','metricsUpdatedAt':'2026-12-02T00:00:00Z','metrics':[{'type':'views','value':123.0,'unit':'count'},{'type':'saves','value':0,'unit':'count'}]}}],'pageInfo':{'hasNextPage':False}}}
  with patch.object(b,'resolve_channel',return_value=ch),patch.object(b,'query',return_value=page):rows,_=b.fetch_metrics(s.DATA,s.BRAND)
  self.assertEqual(rows[0]['views'],123);self.assertEqual(rows[0]['saves'],0);self.assertIsNone(rows[0]['shares']);self.assertEqual(rows[0]['as_of'],'2026-12-02T00:00:00Z');self.assertEqual(rows[0]['window'],'lifetime')
 def test_browser_snapshot_validates_account_and_keeps_rounded(self):
  r={'source':'Metricool UI','network':'instagram','account':s.BRAND['instagram'],'observed_at':'2026-12-02T15:48:00Z','period_from':'2026-11-02','period_to':'2026-12-01','source_url':'https://app.metricool.com/','values':{'views':None,'saves':571},'displayed':{'views':'43.35K'}}
  s.action('browser-snapshot',{'snapshot':r},'live');s.action('browser-snapshot',{'snapshot':r},'live')
  snapshots=s.state('live')['browser_snapshots'];self.assertEqual(len(snapshots),1);self.assertIsNone(snapshots[0]['values']['views']);self.assertEqual(snapshots[0]['displayed']['views'],'43.35K')
  with self.assertRaises(ValueError):s.action('browser-snapshot',{'snapshot':{**r,'account':'@wrong'}},'live')
