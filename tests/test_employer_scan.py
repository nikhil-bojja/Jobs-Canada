import unittest
from collector.employer_scan import Page, objects, locations, ats, same_site, encoded_url, eligible_for_scan
from datetime import datetime, timezone
class TestEmployerScan(unittest.TestCase):
 def test_structured_job(self):
  p=Page('<script type="application/ld+json">{"@graph":[{"@type":"JobPosting","title":"Data Engineer","jobLocation":{"address":{"addressLocality":"Toronto","addressRegion":"ON","addressCountry":"CA"}}}]}</script><a href="/jobs/123">Data Engineer</a>')
  j=list(objects(p.ld[0]))[0]
  self.assertEqual(j['title'],'Data Engineer')
  self.assertEqual(locations(j),('Toronto, ON, CA',False))
  self.assertEqual(p.links,[('/jobs/123','Data Engineer')])
 def test_remote(self):
  self.assertEqual(locations({'jobLocationType':'TELECOMMUTE','applicantLocationRequirements':{'@type':'Country','name':'Canada'}}),('Remote — Canada',True))
 def test_adaptive_scanning(self):
  now=datetime(2026,12,20,tzinfo=timezone.utc)
  self.assertFalse(eligible_for_scan({'status':'error','note':'robots.txt blocks automated reading','checked_at':'2026-12-19T00:00:00+00:00'},now))
  self.assertTrue(eligible_for_scan({'status':'error','note':'robots.txt blocks automated reading','checked_at':'2026-12-01T00:00:00+00:00'},now))
  self.assertTrue(eligible_for_scan({'status':'ok','checked_at':'2026-12-19T00:00:00+00:00'},now))
 def test_url_encoding(self):
  self.assertEqual(encoded_url('https://example.com/carrières?q=données'),'https://example.com/carri%C3%A8res?q=donn%C3%A9es')
 def test_link_guards(self):
  self.assertEqual(ats('https://jobs.ashbyhq.com/example/123'),('ashby','example'))
  self.assertIsNone(ats('https://example.com/jobs'))
  self.assertTrue(same_site('https://example.com','https://careers.example.com/jobs'))
  self.assertFalse(same_site('https://example.com','https://example.com.invalid/jobs'))
