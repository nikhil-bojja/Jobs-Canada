import unittest
from collector.collect import role,canadian,clean
class TestCollector(unittest.TestCase):
 def test_roles(self):
  self.assertEqual(role('Senior Data Engineer'),'Data Engineer')
  self.assertEqual(role('Generative AI Engineer'),'Generative AI Engineer')
  self.assertEqual(role('Senior ML Engineer'),'AI Engineer')
  self.assertIsNone(role('Marketing Manager'))
 def test_location(self):
  self.assertTrue(canadian('Toronto, Ontario'))
  self.assertTrue(canadian('Remote - Canada'))
  self.assertFalse(canadian('Remote - US'))
 def test_clean(self):
  self.assertEqual(clean('<p>Python &amp; SQL</p>'),'Python & SQL')
if __name__=='__main__':unittest.main()
