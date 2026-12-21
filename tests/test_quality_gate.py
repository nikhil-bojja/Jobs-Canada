import copy, unittest
from datetime import date
from collector.quality_gate import validate_discoveries, validate_sources, validate_agent_history, validate_output, https_url, read, ROOT
class TestQualityGate(unittest.TestCase):
 def setUp(self):
  self.row=['Data Engineer','Example','Toronto, Ontario','https://example.com/jobs/1',None,None,'2026-12-20']
  self.today=date(2026,12,20)
 def test_legacy_and_current_rows(self):
  self.assertEqual(validate_discoveries([self.row,self.row[:3]+['https://example.com/jobs/2',None]],self.today),2)
 def test_invalid_discovery(self):
  for index,value in [(0,''),(3,'javascript:alert(1)'),(4,'2026-02-30'),(5,'Unknown'),(6,'2026-12-21')]:
   row=self.row.copy();row[index]=value
   with self.subTest(index=index),self.assertRaises(ValueError):validate_discoveries([row],self.today)
 def test_tracking_duplicate_and_distinct_ids(self):
  other=self.row.copy();other[3]+='?utm_source=test'
  with self.assertRaises(ValueError):validate_discoveries([self.row,other],self.today)
  other[3]='https://example.com/jobs/2'
  self.assertEqual(validate_discoveries([self.row,other],self.today),2)
 def test_unsafe_links(self):
  for u in ('https://user:pass@example.com/x','http://example.com','https://example.com:8080/x','https://localhost/x','https://example.com/a b'):
   self.assertFalse(https_url(u))
 def test_sources(self):
  validate_sources([['Example','ashby','example']])
  for rows in [[['Example','unknown','example']],[['Example','ashby','../bad']],[['Example','ashby','example'],['Other','ashby','EXAMPLE']]]:
   with self.assertRaises(ValueError):validate_sources(rows)
 def test_agent_history(self):
  validate_agent_history([])
  with self.assertRaises(ValueError):validate_agent_history([{'completed_at':'bad'}])
 def test_live_snapshot_and_corruption(self):
  d=read(ROOT/'docs/data/jobs.json')
  validate_output(d)
  for key in ('active_records','freshness','active_by_role','source_statuses'):
   bad=copy.deepcopy(d);bad['quality'][key]=None
   with self.subTest(key=key),self.assertRaises(ValueError):validate_output(bad)
  bad=copy.deepcopy(d);bad['source_intelligence']['deferred']+=1
  with self.assertRaises(ValueError):validate_output(bad)
  bad=copy.deepcopy(d);bad['jobs'][0]['source_links']={'bad':'javascript:alert(1)'}
  with self.assertRaises(ValueError):validate_output(bad)
  bad=copy.deepcopy(d);bad['jobs'][0]['id']=bad['jobs'][1]['id']
  with self.assertRaises(ValueError):validate_output(bad)
