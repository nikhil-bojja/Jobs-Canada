import unittest
from datetime import datetime, timezone, timedelta
from collector.source_health import prepare,update,observe
class TestSourceHealth(unittest.TestCase):
 def test_defer_and_recover(self):
  now=datetime(2026,12,20,tzinfo=timezone.utc)
  src=[['Example','greenhouse','example'],['Other','ashby','other']]
  failure=dict(board='greenhouse:example',company='Example',status='error',error='HTTP Error 404: Not Found')
  state,summary=update({},[failure],src,[],now)
  self.assertEqual(summary['by_kind'],{'obsolete':1})
  self.assertEqual(len(summary['repair_queries']),1)
  state,due,deferred=prepare(src,{'source_memory':state},now+timedelta(hours=3))
  self.assertEqual(due,[src[1]])
  self.assertEqual(deferred,['greenhouse:example'])
  state,due,deferred=prepare(src,{'source_memory':state},now+timedelta(days=2))
  self.assertEqual(len(due),2)
  state,summary=update(state,[dict(failure,status='ok',matches=2,error='')],src,deferred,now+timedelta(days=2))
  self.assertEqual(summary['recovered'],['greenhouse:example'])
  self.assertEqual(state['greenhouse:example']['attempts'],2)
 def test_retry_after_and_new_source(self):
  now=datetime(2026,12,20,tzinfo=timezone.utc)
  row=dict(board='ashby:example',company='Example',status='error',error='HTTP Error 429',retry_after=(now+timedelta(days=3)).isoformat())
  self.assertEqual(observe(None,row,now)['next_eligible'],row['retry_after'])
  src=[['New','lever','new']]
  self.assertEqual(prepare(src,{},now)[1],src)
 def test_bootstrap_and_restrictions(self):
  now=datetime(2026,12,20,tzinfo=timezone.utc)
  src=[['Example','ashby','example']]
  row=dict(board='ashby:example',company='Example',status='error',error='HTTP Error 403')
  state,due,deferred=prepare(src,{'updated_at':now.isoformat(),'sources':[row]},now+timedelta(hours=3))
  self.assertFalse(due)
  self.assertEqual(state['ashby:example']['attempts'],1)
  self.assertEqual(update(state,[],src,deferred,now)[1]['repair_queries'],[])
