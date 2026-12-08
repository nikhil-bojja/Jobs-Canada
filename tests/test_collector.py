import unittest
from collector.collect import role,canadian,clean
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
if __name__=='__main__':unittest.main()
