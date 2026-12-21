import unittest
from datetime import datetime, timezone
from collector.intelligence import provinces, seniority, enrich_jobs, planning, normalize_agent_runs, search_learning
from collector.collect import ROLES, expand_sources, real_vacancy
class TestIntelligence(unittest.TestCase):
 def test_provinces(self):
  self.assertEqual(provinces({'location':'Montréal, QC; Toronto, Ontario'}),['ON','QC'])
  self.assertEqual(provinces({'location':'Remote — Canada'}),[])
  self.assertEqual(provinces({'location':'Ontario, CA'}),[])
  self.assertEqual(provinces({'location':'Halifax, Nova Scotia'}),['NS'])
 def test_seniority(self):
  self.assertEqual(seniority('Senior AI Engineer'),'senior')
  self.assertEqual(seniority('Junior Data Engineer'),'entry')
  self.assertEqual(seniority('Data Engineer'),'unspecified')
 def test_plan(self):
  j=[dict(active=True,location='Toronto, Ontario',role='Data Engineer',source='LinkedIn',title='Data Engineer')]
  enrich_jobs(j)
  now=datetime(2026,12,20,tzinfo=timezone.utc)
  p=planning(j,ROLES,now)
  self.assertEqual(p['active_by_region']['ON'],1)
  self.assertEqual(p['active_by_provider']['LinkedIn'],1)
  self.assertEqual(len(p['queries']),20)
  self.assertEqual(len(p['active_by_role']),15)
  self.assertEqual(len(p['active_by_region']),14)
 def test_expand_new_ats(self):
  rows=[['Data Engineer','Example','Canada','https://example.pinpointhq.com/en/postings/123'],['Data Engineer','Another','Canada','https://another.recruitee.com/o/data-engineer'],['Data Engineer','Third','Canada','https://apply.workable.com/third/j/123']]
  self.assertEqual(expand_sources([],rows),[['Example','pinpoint','example'],['Another','recruitee','another'],['Third','workable','third']])

 def test_real_vacancy(self):
  self.assertFalse(real_vacancy('Data Engineer - Talent Pool'))
  self.assertFalse(real_vacancy('Senior Data Engineer','These opportunities are not associated with a guaranteed placement.'))
  self.assertFalse(real_vacancy('AI Trainer - Physician'))
  self.assertTrue(real_vacancy('AI Evaluation Engineer','Build evaluation pipelines with Python.'))
  self.assertTrue(real_vacancy('Data Engineer','We have a current opening.'))

 def test_learning_from_actual_runs(self):
  row=dict(completed_at='2026-12-20T18:00:00+00:00',by_provider={'Job Bank':dict(queries=4,checked=5,new_urls=2,new_vacancies=2,reconfirmed=1,duplicates=1,rejected=1)})
  self.assertEqual(len(normalize_agent_runs([row,row,{}])),1)
  self.assertEqual(search_learning([row])['Job Bank']['verified_yield'],0.5)
  p=planning([],ROLES,datetime(2026,12,20,tzinfo=timezone.utc),[row])
  self.assertEqual(len(p['queries']),21)
  self.assertEqual(p['queries'][-1]['priority'],'measured yield')
  self.assertEqual(len(planning([],ROLES,datetime(2026,12,20,tzinfo=timezone.utc),[])['queries']),20)
