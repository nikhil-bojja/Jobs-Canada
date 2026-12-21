"""Offline contract tests for each supported adapter. No external requests."""
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from email.message import Message
from collector.collect import board
class TestAdapterContracts(unittest.TestCase):
 def test_adapters(self):
  base=dict(title='Data Engineer',location='Toronto, Ontario',description='Python SQL')
  cases={
   'greenhouse':{'jobs':[dict(title='Data Engineer',location={'name':'Toronto, Ontario'},absolute_url='https://example.com/job/1',content='Python SQL')]},
   'ashby':{'jobs':[dict(base,jobUrl='https://example.com/job/1',descriptionPlain='Python SQL')]},
   'lever':[dict(text='Data Engineer',categories={'location':'Toronto, Ontario'},hostedUrl='https://example.com/job/1',descriptionPlain='Python SQL')],
   'jobicy':{'jobs':[dict(jobTitle='Data Engineer',jobGeo='Canada',url='https://example.com/job/1',jobDescription='Python SQL',companyName='Example')]},
   'arbeitnow':{'data':[dict(base,url='https://example.com/job/1',company_name='Example')]},
   'remoteok':[{},dict(position='Data Engineer',location='Canada',url='https://example.com/job/1',description='Python SQL',company='Example')],
   'smartrecruiters':{'content':[dict(name='Data Engineer',location={'city':'Toronto','region':'Ontario','country':'ca'},postingUrl='https://example.com/job/1',id='1')],'totalFound':1},
   'pinpoint':{'data':[dict(title='Data Engineer',location={'name':'Toronto, Ontario'},url='https://example.com/job/1',description='Python SQL')]},
   'recruitee':{'offers':[dict(title='Data Engineer',locations=[{'city':'Toronto','state':'Ontario','country_code':'CA'}],careers_url='https://example.com/job/1',description='Python SQL')]},
   'workable':{'jobs':[dict(title='Data Engineer',location={'city':'Toronto','region':'Ontario','country_code':'CA'},url='https://example.com/job/1',description='Python SQL')]},
   'himalayas':{'jobs':[dict(title='Data Engineer',locationRestrictions=['Canada'],applicationLink='https://example.com/job/1',description='Python SQL',companyName='Example')],'limit':20,'totalCount':1}}
  for kind,payload in cases.items():
   with self.subTest(kind=kind),patch('collector.collect.fetch',return_value=payload):
    jobs,health=board(['Example',kind,'example'])
    self.assertEqual(health['status'],'ok',health)
    self.assertTrue(jobs)
    self.assertTrue(all(j['role']=='Data Engineer' and j['url']=='https://example.com/job/1' for j in jobs))
 def test_wrong_country_and_nonvacancy(self):
  payload={'jobs':[dict(title='Data Engineer',location={'name':'Ontario, CA'},absolute_url='https://example.com/1'),dict(title='Data Engineer - Talent Pool',location={'name':'Toronto, Ontario'},absolute_url='https://example.com/2')]}
  with patch('collector.collect.fetch',return_value=payload):
   jobs,health=board(['Example','greenhouse','example'])
  self.assertEqual(jobs,[]);self.assertEqual(health['status'],'ok')
 def test_rate_limit(self):
  headers=Message();headers['Retry-After']='3600'
  error=HTTPError('https://example.com',429,'Too Many Requests',headers,None)
  with patch('collector.collect.fetch',side_effect=error):
   jobs,health=board(['Example','greenhouse','example'])
  self.assertEqual(jobs,[]);self.assertEqual(health['status'],'error');self.assertIn('retry_after',health)
 def test_bad_response_is_not_success(self):
  with patch('collector.collect.fetch',return_value={}):
   jobs,health=board(['Example','greenhouse','example'])
  self.assertEqual(jobs,[]);self.assertEqual(health['status'],'error')
