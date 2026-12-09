import json,re,html,hashlib,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/data/jobs.json'
ROLES=['Data Engineer','Analytics Engineer','Database Developer','SQL Developer','PostgreSQL Developer','ETL Developer','Data Quality Engineer','Data Analyst','AI Engineer','Generative AI Engineer','AI Evaluation Engineer','AI Quality Analyst','AI Business Analyst','AI Implementation Specialist','AI Solutions Consultant']
ALIASES={'Data Engineer':['data engineering','big data engineer'],'AI Engineer':['machine learning engineer','ml engineer','applied ai engineer'],'Generative AI Engineer':['genai engineer','llm engineer'],'AI Evaluation Engineer':['ai evaluator','llm evaluation engineer'],'Database Developer':['database engineer'],'PostgreSQL Developer':['postgres developer'],'ETL Developer':['etl engineer'],'AI Solutions Consultant':['ai solutions architect'],'Data Quality Engineer':['data quality analyst']}
ALIASES.update({
'Data Engineer': ['data engineering','big data engineer','data platform engineer','cloud data engineer','data pipeline engineer','data infrastructure engineer','ingénieur de données'],
'Analytics Engineer':['analytics engineering','dbt developer','dbt engineer','data analytics engineer'],
'Database Developer':['database engineer','database programmer','database development'],
'SQL Developer':['t-sql developer','pl/sql developer','sql programmer'],
'PostgreSQL Developer':['postgres developer','postgresql engineer','postgres engineer'],
'ETL Developer':['etl engineer','elt developer','data integration developer','data integration engineer'],
'Data Quality Engineer':['data quality analyst','data validation engineer','data testing engineer','data quality specialist'],
'Data Analyst':['business intelligence analyst','bi analyst','reporting analyst','analyste de données'],
'AI Engineer':['machine learning engineer','ml engineer','applied ai engineer','ai software engineer','artificial intelligence engineer','machine learning developer','ai developer','applied machine learning engineer'],
'Generative AI Engineer':['genai engineer','llm engineer','generative ai developer','gen ai engineer','rag engineer','llm application engineer'],
'AI Evaluation Engineer':['ai evaluator','llm evaluation engineer','model evaluation engineer','ai evaluation specialist','llm evaluator','ai trainer','ai rater'],
'AI Quality Analyst':['ai quality assurance analyst','ai qa analyst','ai qa engineer','llm quality analyst','ai testing engineer','ai quality engineer'],
'AI Business Analyst':['artificial intelligence business analyst','business analyst ai','genai business analyst'],
'AI Implementation Specialist':['ai implementation consultant','ai deployment specialist','ai integration specialist','ai adoption specialist','ai implementation engineer'],
'AI Solutions Consultant':['ai solutions architect','ai solution consultant','ai consultant','ai solutions engineer','genai solutions architect']})
GTA=r'toronto|mississauga|brampton|markham|vaughan|oakville|scarborough|north york|richmond hill|etobicoke|burlington|milton|pickering|ajax|oshawa'
ONTARIO=r'\b(?:ontario|toronto|mississauga|brampton|markham|vaughan|oakville|scarborough|north york|richmond hill|etobicoke|burlington|milton|pickering|ajax|oshawa|ottawa|waterloo|kitchener|cambridge|hamilton|guelph|kingston|barrie|windsor|sudbury|thunder bay|st\.? catharines|niagara falls|peterborough|sarnia|brantford|north bay|sault ste\.? marie|orillia|belleville|cornwall|woodstock|chatham|stratford|timmins|newmarket|aurora|whitby|clarington|caledon|halton hills|orangeville|owen sound|brockville|kenora)\b|(?:,\s*ON\b)|(?:london\s*[,–-]\s*(?:on|ontario))'
CAN=r'\b(?:canada|canadian|ontario|quebec|québec|british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick|newfoundland|vancouver|burnaby|calgary|edmonton|montreal|montréal|ottawa|waterloo|kitchener|winnipeg|halifax|victoria|'+GTA+r')\b'
SKILLS=['Python','SQL','PostgreSQL','Spark','Snowflake','Databricks','dbt','Airflow','AWS','Azure','GCP','Power BI','Tableau','ETL','RAG','LangChain','PyTorch','TensorFlow','LLM','Docker','Kubernetes','Excel']
ALIASES['Data Engineer'] += ['big data developer','ingénieur de données','ingénieur des données','data and ai engineer','data & ai engineer','data warehouse engineer']
ALIASES['Database Developer'] += ['database analyst','database administrator','database application developer','développeur de bases de données']
ALIASES['PostgreSQL Developer'] += ['postgresql database engineer','postgresql database administrator','postgresql dba','postgres dba','administrateur de bases de données postgresql']
ALIASES['Data Analyst'] += ['business data analyst','information technology data analyst','analyste des données']
ALIASES['AI Business Analyst'] += ['business analyst - genai','business analyst – genai','business analyst - ai','business analyst, ai','data & ai business analyst','ai business consultant']
ALIASES['AI Implementation Specialist'] += ['ai implementation strategist','ai implementation and integration manager','ai process lead']
ALIASES['AI Engineer'] += ['ai/ml engineer','ml/ai engineer','system software engineer - ai','forward deployed ai engineer']
ALIASES['AI Evaluation Engineer'] += ['ai model evaluation','ai evaluation analyst','ai evaluation researcher']
ALIASES['ETL Developer'] += ['data migration engineer','etl senior developer','etl/elt developer']
def role(title):
 matches=[(len(a),r) for r in ROLES for a in [r]+ALIASES.get(r,[]) if re.search(r'\b'+re.escape(a)+r'\b',title,re.I)]
 if matches:return max(matches)[1]
def canadian(loc):
 if not loc:return False
 if re.search(r'\b(?:canada|canadian)\b',loc,re.I):return True
 # A US state/country suffix must not turn Ontario, California into Ontario, Canada.
 if re.search(r'\b(?:united states|usa|california)\b|,\s*(?:CA|NY|TX|MA|WA|FL|IL|NJ|OH|MI|PA|GA|NC|OR|AZ|CO|VA|MD|IN|WI|MN|TN|UT)\b',loc):return False
 return bool(re.search(CAN,loc,re.I) or re.search(ONTARIO,loc,re.I) or re.search(r'\b(?:yukon|nunavut|northwest territories|prince edward island|regina|saskatoon|fredericton|moncton|saint john|kelowna|surrey|richmond|whitehorse|yellowknife|iqaluit|charlottetown|st\.? john.s|red deer|lethbridge|kamloops|nanaimo|gatineau|laval|sherbrooke|trois-rivières)\b|,\s*(?:BC|AB|SK|MB|ON|QC|NB|NS|PE|NL|NT|NU|YT)\b',loc,re.I))
def himalayas_entries():
 entries=[]; warnings=[]
 # Page fairly across all titles before reading deeper pages; public allowance is shared.
 pending=set(ROLES)
 for page_no in range(1,6):
  for target in ROLES:
   if target not in pending:continue
   query=urllib.parse.urlencode({'q':target,'country':'CA','exclude_worldwide':'true','sort':'recent','page':page_no})
   try:
    response=fetch('https://himalayas.app/jobs/api/search?'+query)
   except Exception as err:
    warnings.append(str(err)[:120]);return entries,warnings
   batch=response['jobs'];entries.extend(batch)
   if not batch or page_no*int(response.get('limit') or 20)>=int(response.get('totalCount') or 0):pending.discard(target)
  if not pending:break
 if pending:warnings.append('Five-page per-role cap reached for '+str(len(pending))+' searches')
 return entries,warnings
def clean(s):return re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',html.unescape(s or ''))).strip()
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'CanadaCareerRadar/1.0','Accept':'application/json'}),timeout=20) as r:return json.load(r)
def board(src):
 company,typ,slug=src
 warnings=[]
 try:
  if typ=='greenhouse': entries=fetch('https://boards-api.greenhouse.io/v1/boards/'+slug+'/jobs?content=true')['jobs']
  elif typ=='ashby': entries=fetch('https://api.ashbyhq.com/posting-api/job-board/'+slug)['jobs']
  elif typ=='jobicy': entries=fetch('https://jobicy.com/api/v2/remote-jobs?count=100&geo=canada')['jobs']
  elif typ=='himalayas':
   entries,warnings=himalayas_entries()
  elif typ=='arbeitnow': entries=fetch('https://www.arbeitnow.com/api/job-board-api')['data']
  elif typ=='remoteok': entries=[j for j in fetch('https://remoteok.com/api') if j.get('position')]
  elif typ=='smartrecruiters':
   entries=[]
   for offset in range(0,1000,100):
    page=fetch('https://api.smartrecruiters.com/v1/companies/'+slug+'/postings?country=ca&limit=100&offset='+str(offset))
    entries.extend(page['content'])
    if len(entries)>=page['totalFound'] or not page['content']:break
  else:
   entries=[]
   for skip in range(0,3000,100):
    batch=fetch('https://api.lever.co/v0/postings/'+slug+'?mode=json&limit=100&skip='+str(skip))
    entries.extend(batch)
    if len(batch)<100:break
   else:warnings.append('Lever 3000-posting cap reached')
  jobs=[]
  for j in entries:
   if typ=='greenhouse':title=j['title'];loc=(j.get('location') or {}).get('name','');url=j.get('absolute_url');desc=j.get('content');posted=None
   elif typ=='ashby':title=j['title'];loc=j.get('location','');url=j.get('jobUrl');desc=j.get('descriptionPlain');posted=j.get('publishedAt')
   elif typ=='jobicy':title=j['jobTitle'];loc=j.get('jobGeo','');url=j.get('url');desc=j.get('jobDescription');posted=j.get('pubDate');company=j.get('companyName','Unknown')
   elif typ=='himalayas':
    title=j['title'];countries=j.get('locationRestrictions') or []
    if not any(str(x).lower() in ('canada','ca') for x in countries):continue
    if j.get('expiryDate') and datetime.fromtimestamp(j['expiryDate'],timezone.utc)<=datetime.now(timezone.utc):continue
    loc='Remote — Canada';url=j.get('applicationLink') or j.get('guid');desc=j.get('description');company=j.get('companyName','Unknown');posted=None
   elif typ=='arbeitnow':title=j['title'];loc=j.get('location','');url=j.get('url');desc=j.get('description');company=j.get('company_name','Unknown');posted=datetime.fromtimestamp(j['created_at'],timezone.utc).isoformat() if j.get('created_at') else None
   elif typ=='remoteok':title=j['position'];loc=j.get('location','');url=j.get('url');desc=j.get('description');company=j.get('company','Unknown');posted=j.get('date')
   elif typ=='smartrecruiters':
    title=j['name'];place=j.get('location',{});loc=', '.join(str(place.get(k) or '') for k in ('city','region','country'));loc=loc.replace(', ca',', Canada').replace(', CA',', Canada');url=j.get('postingUrl') or 'https://jobs.smartrecruiters.com/'+slug+'/'+str(j['id']);desc='';posted=j.get('releasedDate')
   else:title=j['text'];loc='; '.join((j.get('categories') or {}).get('allLocations') or [(j.get('categories') or {}).get('location','')]);url=j.get('hostedUrl');desc=j.get('descriptionPlain');posted=datetime.fromtimestamp(j['createdAt']/1000,timezone.utc).isoformat() if j.get('createdAt') else None
   r=role(title)
   if not r or not canadian(loc) or not url or not url.startswith('https://'):continue
   d=clean(desc);key=hashlib.sha256((company.lower()+'|'+title.lower()+'|'+loc.lower()).encode()).hexdigest()[:24]
   jobs.append(dict(id=key,title=title,role=r,company=company,location=loc,url=url,source=typ,board=typ+':'+slug,posted_at=posted,skills=[s for s in SKILLS if re.search(r'\b'+re.escape(s)+r'\b',d,re.I)],gta=bool(re.search(GTA,loc,re.I)),ontario=bool(re.search(ONTARIO,loc,re.I)),remote=typ in ('jobicy','remoteok','himalayas') or (typ=='arbeitnow' and bool(j.get('remote'))) or 'remote' in loc.lower() or bool(j.get('isRemote'))))
  return jobs,dict(company=src[0],board=typ+':'+slug,status='partial' if warnings else 'ok',matches=len(jobs),**({'error':'; '.join(warnings)} if warnings else {}))
 except Exception as e:return [],dict(company=src[0],board=typ+':'+slug,status='error',error=str(e)[:180])
def search_discoveries(old=None):
 old=old or {}
 path=ROOT/'collector/search_discoveries.json'
 jobs=[]
 today=datetime.now(timezone.utc).date()
 if not path.exists():return jobs,dict(company='Web search',board='web:manual',status='ok',matches=0)
 for title,company,loc,url,deadline,*override in json.loads(path.read_text()):
  if deadline and today>datetime.fromisoformat(deadline).date():continue
  r=(override[0] if override and override[0] else role(title))
  if not r:continue
  key=hashlib.sha256((company.lower()+'|'+title.lower()+'|'+loc.lower()).encode()).hexdigest()[:24]
  discovered=override[1] if len(override)>1 and override[1] else old.get(key,{}).get('first_seen','2026-12-07')
  try: discovered_date=datetime.fromisoformat(discovered).date()
  except (ValueError,TypeError):continue
  if today>discovered_date+timedelta(days=14):continue
  host=urllib.parse.urlparse(url).hostname or 'unknown'
  provider='LinkedIn' if host.endswith('linkedin.com') else 'Indeed' if host.endswith('indeed.com') else 'Job Bank' if host.endswith('jobbank.gc.ca') else 'Jobillico' if host.endswith('jobillico.com') else 'Eluta' if host.endswith('eluta.ca') else 'Glassdoor' if host.endswith('glassdoor.ca') or host.endswith('glassdoor.com') else 'Monster' if host in ('monster.ca','monster.com') or host.endswith(('.monster.ca','.monster.com')) else 'ZipRecruiter' if host in ('ziprecruiter.com','ziprecruiter.ca') or host.endswith(('.ziprecruiter.com','.ziprecruiter.ca')) else 'Talent.com' if host=='talent.com' or host.endswith('.talent.com') else 'Wellfound' if host=='wellfound.com' or host.endswith('.wellfound.com') else 'Workopolis' if host=='workopolis.com' or host.endswith('.workopolis.com') else host
  if not url.startswith('https://') or not canadian(loc):continue
  jobs.append(dict(id=key,title=title,role=r,company=company,location=loc,url=url,source=provider,board='web:manual',posted_at=None,skills=[],gta=bool(re.search(GTA,loc,re.I)),ontario=bool(re.search(ONTARIO,loc,re.I)),remote='remote' in loc.lower(),deadline=deadline,verification='Indexed web discovery; confirm open on source',discovered_at=discovered_date.isoformat()))
 return jobs,dict(company='Web search discoveries',board='web:manual',status='ok',matches=len(jobs))
def parse_time(value):
 if not isinstance(value,str):return None
 try:
  t=datetime.fromisoformat(value.replace('Z','+00:00'))
  return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
 except ValueError:return None
def expired(job,now):
 value=job.get('deadline')
 if not value:return False
 try:return datetime.fromisoformat(str(value).replace('Z','+00:00')).date()<now.date()
 except ValueError:return False
def validate_snapshot(snapshot):
 now=parse_time(snapshot['updated_at'])
 if not now:raise ValueError('Missing collection timestamp')
 seen=set()
 for j in snapshot['jobs']:
  if not j.get('id') or j['id'] in seen:raise ValueError('Duplicate or missing job ID')
  seen.add(j['id'])
  first,last=parse_time(j.get('first_seen')),parse_time(j.get('last_seen'))
  if not first or not last or not first<=last<=now:raise ValueError('Invalid discovery timestamps for '+j['id'])
  if j.get('role') not in ROLES or not isinstance(j.get('active'),bool):raise ValueError('Invalid job classification')
  if any(not isinstance(j.get(k),bool) for k in ('ontario','gta','remote')):raise ValueError('Invalid region flags')
  if not str(j.get('url','')).startswith('https://'):raise ValueError('Invalid job URL')
  if j['active'] and expired(j,now):raise ValueError('Expired job still active')
def main():
 now=datetime.now(timezone.utc);stamp=now.isoformat()
 sources=json.loads((ROOT/'collector/sources.json').read_text())
 previous=json.loads(OUT.read_text()) if OUT.exists() else {'jobs':[]}
 old={j['id']:j for j in previous['jobs']}
 with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(board,sources))
 results.append(search_discoveries(old))
 try:
  from employer_scan import scan
  results.extend(scan(board,role,canadian,clean,GTA,ONTARIO,SKILLS))
 except Exception as exc:
  results.append(([],dict(company='Official career directory',board='employer:directory',status='error',error=str(exc)[:180])))
 health=[h for _,h in results];good={h['board'] for h in health if h['status']=='ok'}
 found={}
 for jobs,_ in results:
  for j in jobs:
   if expired(j,now):continue
   prior=old.get(j['id'],{})
   first=parse_time(prior.get('first_seen'))
   j.update(first_seen=prior['first_seen'] if first and first<=now else stamp,last_seen=stamp,active=True)
   j['source_links']={j['source']:j['url']}
   if j['id'] not in found:found[j['id']]=j
   else:
    existing=found[j['id']]
    existing['source_links'].update(j['source_links'])
    existing['skills']=sorted(set(existing['skills']+j['skills']))
    if not existing.get('posted_at') and j.get('posted_at'):existing['posted_at']=j['posted_at']
    existing['also_seen_on']=sorted(set(existing.get('also_seen_on',[])+[j['source']]))
 for k,j in old.items():
  first=parse_time(j.get('first_seen'))
  if k not in found and first and first>now-timedelta(days=400):
   if j.get('board','').startswith(('jobicy:','remoteok:','arbeitnow:','himalayas:')):
    if datetime.fromisoformat(j.get('last_seen',j['first_seen']))<now-timedelta(days=3):j['active']=False
   elif j.get('board') in good or datetime.fromisoformat(j.get('last_seen',j['first_seen']))<now-timedelta(days=7):j['active']=False
   if expired(j,now):j['active']=False
   found[k]=j
 OUT.parent.mkdir(parents=True,exist_ok=True)
 finished=datetime.now(timezone.utc);completed=finished.isoformat()
 observed=[parse_time(j.get('first_seen')) for j in found.values()]
 prior_start=parse_time(previous.get('history_started_at'))
 if prior_start:observed.append(prior_start)
 start=min([x for x in observed if x and x<=finished],default=now)
 # A cached web-search file alone is not evidence that a live feed succeeded.
 live_good={h['board'] for h in health if h['status']=='ok' and h['board']!='web:manual'}
 if not live_good and previous.get('jobs'):raise RuntimeError('No live sources responded; retain previous published snapshot')
 runs=[r for r in previous.get('collection_runs',[]) if parse_time(r.get('completed_at')) and parse_time(r['completed_at'])>finished-timedelta(days=400)]
 runs.append(dict(started_at=stamp,completed_at=completed,successful_sources=len(live_good),partial_sources=sum(h['status']=='partial' for h in health),failed_sources=sum(h['status'] not in ('ok','partial') for h in health),active_count=sum(j['active'] for j in found.values()),new_count=sum(k not in old for k in found)))
 snapshot=dict(updated_at=completed,last_success=completed if live_good else previous.get('last_success'),history_started_at=start.isoformat(),collection_runs=runs,sources=health,jobs=list(found.values()))
 validate_snapshot(snapshot)
 temp=OUT.with_suffix('.tmp');temp.write_text(json.dumps(snapshot,ensure_ascii=False));temp.replace(OUT)
 print(f'{len(good)}/{len(sources)} sources successful; {sum(j["active"] for j in found.values())} active jobs')
if __name__=='__main__':main()
