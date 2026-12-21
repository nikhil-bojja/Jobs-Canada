"""Fail-closed validation for inputs and generated dashboard data."""
import argparse, json, re, hashlib
from collections import Counter
from datetime import datetime, timezone, date
from pathlib import Path
from urllib.parse import urlsplit
from .collect import ROLES, canonical_posting_url, validate_snapshot
from .intelligence import normalize_agent_runs
ROOT=Path(__file__).resolve().parents[1]
KINDS={'greenhouse','ashby','lever','jobicy','smartrecruiters','remoteok','arbeitnow','himalayas','pinpoint','recruitee','workable'}
def require(ok,message):
 if not ok:raise ValueError(message)
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def https_url(value):
 if not isinstance(value,str) or not value.startswith('https://') or any(x.isspace() or ord(x)<32 for x in value):return False
 try:
  p=urlsplit(value)
  return bool(p.hostname and not p.username and not p.password and p.port in (None,443) and '.' in p.hostname and not p.hostname.endswith(('.localhost','.local','.internal')))
 except ValueError:return False
def day(value):
 if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('Expected YYYY-MM-DD')
 return date.fromisoformat(value)
def validate_discoveries(rows,today):
 require(isinstance(rows,list),'Discovery file must be an array')
 seen=set()
 for n,row in enumerate(rows,1):
  prefix=f'Discovery row {n}: '
  require(isinstance(row,list) and 5<=len(row)<=7,prefix+'invalid shape')
  title,company,location,url,deadline=row[:5]
  require(all(isinstance(x,str) and x.strip() for x in (title,company,location)),prefix+'missing metadata')
  require(https_url(url),prefix+'invalid HTTPS URL')
  key=canonical_posting_url(url)
  require(key not in seen,prefix+'duplicate canonical URL')
  seen.add(key)
  if deadline is not None:day(deadline)
  if len(row)>5:require(row[5] is None or row[5] in ROLES,prefix+'unknown role override')
  if len(row)>6:require(day(row[6])<=today,prefix+'future discovery date')
 return len(rows)
def validate_sources(sources):
 require(isinstance(sources,list) and sources,'Missing configured source array')
 seen=set()
 for row in sources:
  require(isinstance(row,list) and len(row)==3 and all(isinstance(x,str) and x.strip() for x in row),'Invalid source tuple')
  company,kind,slug=row
  require(kind in KINDS,'Unsupported source adapter: '+kind)
  require(bool(re.fullmatch(r'[A-Za-z0-9_-]+',slug)),'Unsafe board identifier: '+slug)
  key=(kind,slug.casefold());require(key not in seen,'Duplicate source: '+str(key));seen.add(key)
def validate_agent_history(rows):
 require(isinstance(rows,list) and len(rows)<=80,'Invalid search history size')
 require(len(normalize_agent_runs(rows))==len(rows),'Malformed or duplicate search outcome rows')
def check_inputs(root=ROOT):
 count=validate_discoveries(read(root/'collector/search_discoveries.json'),datetime.now(timezone.utc).date())
 validate_sources(read(root/'collector/sources.json'))
 validate_agent_history(read(root/'collector/agent_runs.json'))
 print(f'Input validation passed: {count} curated posting URLs, source configuration and search reports.')
def validate_output(d,previous=None):
 require(isinstance(d,dict) and isinstance(d.get('jobs'),list) and isinstance(d.get('sources'),list),'Invalid generated data shape')
 validate_snapshot(d)
 jobs=d['jobs'];active=[j for j in jobs if j['active']];ids={j['id'] for j in jobs};seen=set()
 for j in jobs:
  require(all(isinstance(j.get(k),str) and j[k].strip() for k in ('title','company','location','source')),'Missing vacancy metadata: '+j['id'])
  require(https_url(j['url']),'Unsafe primary URL: '+j['id'])
  require(isinstance(j.get('source_links',{}),dict) and all(https_url(u) for u in j.get('source_links',{}).values()),'Unsafe source link: '+j['id'])
  require(isinstance(j.get('source_urls',[]),list) and all(https_url(u) for u in j.get('source_urls',[])),'Unsafe alternate URL: '+j['id'])
  if j.get('duplicate_of'):require(not j['active'] and j['duplicate_of'] in ids and j['duplicate_of']!=j['id'],'Invalid duplicate history: '+j['id'])
  if j['active']:
   url=canonical_posting_url(j['url']);require(url not in seen,'Duplicate active posting: '+url);seen.add(url)
   require(j.get('freshness') in ('observed_in_feed','recent_web_discovery','cached_unconfirmed'),'Invalid active freshness: '+j['id'])
 q=d.get('quality',{})
 require(q.get('active_records')==len(active),'Active count mismatch')
 require(q.get('freshness')==dict(Counter(j['freshness'] for j in active)),'Freshness totals mismatch')
 require(q.get('active_by_role')==dict(Counter(j['role'] for j in active)),'Role totals mismatch')
 require(q.get('source_statuses')==dict(Counter(s['status'] for s in d['sources'])),'Source status totals mismatch')
 s=d.get('source_intelligence',{});feeds=s.get('feeds',[])
 require(s.get('configured')==len(feeds)==len({x['board'] for x in feeds}),'Configured feed total mismatch')
 require(s.get('attempted',-1)+s.get('deferred',-1)==s.get('configured'),'Feed attempt/cooldown accounting mismatch')
 require(s.get('by_kind')==dict(Counter(x['kind'] for x in feeds)),'Feed status accounting mismatch')
 for x in feeds:require(type(x.get('attempts')) is int and 0<=x.get('successful',-1)<=x['attempts'],'Invalid source history')
 require(any(x.get('status')=='ok' and x.get('board')!='web:manual' for x in d['sources']),'No successful live source')
 runs=d.get('collection_runs',[])
 require(runs and runs[-1].get('active_count')==len(active) and runs[-1].get('completed_at')==d['updated_at'],'Collection history mismatch')
 p=d.get('search_plan',{})
 require(set(p.get('active_by_role',{}))==set(ROLES) and sum(p['active_by_role'].values())==len(active),'Search role coverage mismatch')
 require(isinstance(p.get('queries'),list) and p['queries'],'Missing search plan')
 validate_agent_history(d.get('agent_runs'))
 if previous:
  require(d['updated_at']>=previous['updated_at'],'Collection timestamp moved backwards')
  old={j['id']:j for j in previous['jobs']}
  # Historic IDs may age out under the 400-day retention policy, never silently lose recent tracked records.
  now=datetime.fromisoformat(d['updated_at'])
  from datetime import timedelta
  recent={k for k,v in old.items() if datetime.fromisoformat(v['first_seen'].replace('Z','+00:00'))>now-timedelta(days=399)}
  require(recent<=ids,'Recent history unexpectedly disappeared')
  old_active=sum(j['active'] for j in old.values())
  old_success=sum(s.get('status')=='ok' and s.get('board')!='web:manual' for s in previous.get('sources',[]))
  new_success=sum(s.get('status')=='ok' and s.get('board')!='web:manual' for s in d['sources'])
  # A legitimate expiry sweep is allowed; a large drop combined with severe source loss is not.
  require(not(old_active>=40 and len(active)<old_active*.65 and old_success>=10 and new_success<old_success*.5),'Inventory collapse coincides with source outage; keep last good snapshot')
 return dict(active_records=len(active),total_records=len(jobs),source_attempts=len(d['sources']))
def check_output(root=ROOT,previous_path=None):
 d=read(root/'docs/data/jobs.json')
 report=validate_output(d,read(previous_path) if previous_path else None)
 market=read(root/'docs/data/market.json')
 require(isinstance(market.get('role_map'),dict) and isinstance(market.get('history'),dict) and isinstance(market.get('outlook'),dict),'Invalid market data schema')
 employers=read(root/'docs/data/employers.json')
 require(isinstance(employers.get('employers'),list) and employers.get('candidate_count')==len(employers['employers']),'Employer directory total mismatch')
 print('Generated snapshot validation passed:',report)
 return report
def manifest(root=ROOT):
 # Hash exact bytes of the files used by the public UI, not merely a success-looking older deployment.
 paths=['index.html','app.js','company.js','market.js','data/jobs.json','data/market.json','data/employers.json']
 return {p:hashlib.sha256((root/'docs'/p).read_bytes()).hexdigest() for p in paths}
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('stage',choices=['input','output','manifest'])
 parser.add_argument('--previous')
 args=parser.parse_args()
 if args.stage=='input':check_inputs()
 elif args.stage=='output':check_output(previous_path=args.previous)
 else:print(json.dumps(manifest(),separators=(',',':')))
if __name__=='__main__':main()
