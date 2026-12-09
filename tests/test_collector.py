import unittest
from collector.collect import role,canadian,clean,validate_snapshot,expired
from datetime import datetime,timezone
class TestCollector(unittest.TestCase):
 def test_roles(self):
  self.assertEqual(role('Senior Data Engineer'),'Data Engineer')
  self.assertEqual(role('Generative AI Engineer'),'Generative AI Engineer')
  self.assertEqual(role('Senior ML Engineer'),'AI Engineer')
  self.assertIsNone(role('Marketing Manager'))
  self.assertEqual(role('GenAI Business Analyst'),'AI Business Analyst')
  self.assertEqual(role('PostgreSQL Database Engineer'),'PostgreSQL Developer')
  self.assertEqual(role('Ingénieur des données'),'Data Engineer')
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
if __name__=='__main__':unittest.main()
