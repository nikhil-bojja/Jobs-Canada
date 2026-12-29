import unittest
from collector.collect import role,canadian,clean,validate_snapshot,expired,expand_sources,canonical_posting_url,deduplicate_active_urls,resolve_job_id,url_index,quality_summary
from datetime import datetime,timezone
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import json
from collector.collect import search_discoveries,retain_unobserved
class TestCollector(unittest.TestCase):
 def test_roles(self):
  self.assertEqual(role('Senior Data Engineer'),'Data Engineer')
  self.assertEqual(role('Generative AI Engineer'),'Generative AI Engineer')
  self.assertEqual(role('Senior ML Engineer'),'AI Engineer')
  self.assertIsNone(role('Marketing Manager'))
  self.assertEqual(role('GenAI Business Analyst'),'AI Business Analyst')
  self.assertEqual(role('PostgreSQL Database Engineer'),'PostgreSQL Developer')
  self.assertEqual(role('Ingénieur des données'),'Data Engineer')
 def test_extended_aliases(self):
  self.assertEqual(role('Développeur SQL'),'SQL Developer')
  self.assertEqual(role('Ingenieur qualite des donnees'),'Data Quality Engineer')
  self.assertEqual(role('AI Enablement Specialist'),'AI Implementation Specialist')
  self.assertEqual(role('Senior Data Analytics Developer'),'Analytics Engineer')
 def test_curated_ats_expansion(self):
  seeds=[['Example','greenhouse','example']]
  discoveries=[['Data Engineer','Example','Canada','https://job-boards.greenhouse.io/example/jobs/1'],['Data Analyst','New','Canada','https://jobs.ashbyhq.com/new/123'],['Data Analyst','Fake','Canada','https://jobs.ashbyhq.com.evil.com/fake/123']]
  self.assertEqual(expand_sources(seeds,discoveries),seeds+[['New','ashby','new']])
 def test_canonical_duplicate(self):
  self.assertEqual(canonical_posting_url('https://ca.indeed.com/viewjob?utm_source=x&jk=123#top'),'https://ca.indeed.com/viewjob?jk=123')
  self.assertNotEqual(canonical_posting_url('https://ca.indeed.com/viewjob?jk=123'),canonical_posting_url('https://ca.indeed.com/viewjob?jk=456'))
  j=dict(active=True,source='Official career page',source_links={},skills=[],first_seen='2026-12-01',url='https://example.com/job/1')
  a={'a':dict(j,id='a'),'b':dict(j,id='b',url=j['url']+'?utm_source=test')}
  deduplicate_active_urls(a)
  self.assertTrue(a['a']['active'])
  self.assertFalse(a['b']['active'])
  self.assertEqual(a['b']['duplicate_of'],'a')
 def test_distinct_requisitions(self):
  a=dict(id='base',source='greenhouse',url='https://job-boards.greenhouse.io/acme/jobs/1',active=True,first_seen='2026-12-01')
  b=dict(a,url='https://job-boards.greenhouse.io/acme/jobs/2')
  index=url_index([a])
  new=resolve_job_id(b,{'base':a},{},index)
  self.assertNotEqual(new,'base')
  self.assertEqual(resolve_job_id(a,{'base':a},{},index),'base')
  b['id']=new
  self.assertEqual(url_index([a,b])[b['url']],new)
 def test_quality_summary(self):
  jobs={'a':dict(active=True,company='Example',role='Data Engineer',freshness='observed_in_feed'),'b':dict(active=False,duplicate_of='a')}
  q=quality_summary(jobs,[dict(status='ok'),dict(status='error')])
  self.assertEqual(q['active_records'],1)
  self.assertEqual(q['freshness'],{'observed_in_feed':1})
  self.assertEqual(q['duplicate_history'],1)
 def test_location(self):
  self.assertTrue(canadian('Toronto, Ontario'))
  self.assertTrue(canadian('Remote - Canada'))
  self.assertFalse(canadian('Remote - US'))
  self.assertFalse(canadian('Ontario, CA'))
  self.assertFalse(canadian('Hamilton, OH'))
  self.assertTrue(canadian('Regina, SK'))
  self.assertTrue(canadian('Whitehorse, YT'))
  self.assertTrue(canadian('Charlottetown, PE'))
 def test_clean(self):
  self.assertEqual(clean('<p>Python &amp; SQL</p>'),'Python & SQL')
 def test_snapshot_integrity(self):
  stamp='2026-12-09T11:14:00+00:00'
  job=dict(id='example',title='Data Engineer',role='Data Engineer',url='https://example.com/jobs/1',active=True,ontario=True,gta=True,remote=False,first_seen='2026-12-07T00:00:00+00:00',last_seen=stamp,deadline=None)
  def validate(*jobs):validate_snapshot(dict(updated_at=stamp,jobs=list(jobs)))
  validate(job)
  with self.assertRaises(ValueError):validate(job,job)
  with self.assertRaises(ValueError):validate(dict(job,first_seen='2026-12-10T00:00:00Z'))
  with self.assertRaises(ValueError):validate(dict(job,deadline='2026-12-08'))
  validate(dict(job,deadline='2026-12-08',active=False))
  self.assertFalse(expired(dict(deadline='2026-12-09'),datetime.fromisoformat(stamp)))
 def test_discovery_ageout_preserves_history(self):
  start='2026-12-07'
  stamp=start+'T00:00:00+00:00'
  url='https://example.com/job/1'
  row=['Data Engineer','Example','Toronto, Ontario',url,None,'Data Engineer',start]
  with TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'collector').mkdir()
   manifest=root/'collector/search_discoveries.json'
   manifest.write_text(json.dumps([row]))
   with patch('collector.collect.ROOT',root):
    aged=set()
    first_day=datetime.fromisoformat('2026-12-21T12:00:00+00:00')
    jobs,health=search_discoveries(now=first_day,aged_urls=aged)
    self.assertEqual(len(jobs),1)
    self.assertFalse(aged)
    old=dict(jobs[0],first_seen=stamp,last_seen=stamp,active=True)
    cutoff=datetime.fromisoformat('2026-12-22T00:00:00+00:00')
    jobs,health=search_discoveries(now=cutoff,aged_urls=aged)
    self.assertEqual(jobs,[])
    self.assertEqual(aged,{url})
    kept=retain_unobserved(old,cutoff,{health['board']},aged)
    self.assertFalse(kept['active'])
    self.assertEqual(kept['freshness'],'needs_verification')
    for key in ['id','first_seen','last_seen','url','discovered_at']:
     self.assertEqual(kept[key],old[key])
    self.assertTrue(old['active'])
    self.assertEqual(retain_unobserved(kept,cutoff,{health['board']},aged)['freshness'],'needs_verification')
    self.assertEqual(retain_unobserved(dict(old,deadline='2026-12-21'),cutoff,{health['board']},aged)['freshness'],'inactive')
    self.assertEqual(retain_unobserved(dict(old,duplicate_of='other'),cutoff,{health['board']},aged)['freshness'],'inactive')
    self.assertEqual(retain_unobserved(old,cutoff,{health['board']},set())['freshness'],'inactive')
    # Explicitly refreshed evidence is an eligible input; it retains the same ID.
    row[-1]='2026-12-22';manifest.write_text(json.dumps([row]))
    aged.clear()
    jobs,health=search_discoveries(now=cutoff,aged_urls=aged)
    self.assertEqual(jobs[0]['id'],old['id'])
    self.assertFalse(aged)
if __name__=='__main__':unittest.main()
