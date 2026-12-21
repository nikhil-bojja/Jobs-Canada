"""Deterministic discovery planning and quality metadata; no external searches here."""
import re
from collections import Counter
from datetime import datetime, timezone
PROVINCES={
 'ON':('ontario','toronto','mississauga','brampton','ottawa','waterloo','kitchener','hamilton','markham','oakville','guelph','windsor','kingston','london, on','barrie','vaughan','pickering','oshawa'),
 'QC':('quebec','québec','montreal','montréal','laval','gatineau','sherbrooke','dorval','longueuil','trois-rivières','saint-jean-sur-richelieu'),
 'BC':('british columbia','vancouver','victoria','burnaby','kelowna','surrey','abbotsford','kamloops','nanaimo'),
 'AB':('alberta','calgary','edmonton','red deer','lethbridge'),
 'MB':('manitoba','winnipeg','brandon, mb'),
 'SK':('saskatchewan','regina','saskatoon'),
 'NB':('new brunswick','nouveau-brunswick','fredericton','moncton','saint john','florenceville-bristol'),
 'NS':('nova scotia','nouvelle-écosse','halifax','dartmouth'),
 'NL':('newfoundland','labrador','st. john’s',"st. john's",'st johns'),
 'PE':('prince edward island','île-du-prince-édouard','charlottetown'),
 'YT':('yukon','whitehorse'),
 'NT':('northwest territories','yellowknife'),
 'NU':('nunavut','iqaluit')}
REGIONS={'ON':'Ontario','QC':'Quebec','BC':'British Columbia','AB':'Alberta','MB':'Manitoba','SK':'Saskatchewan','NB':'New Brunswick','NS':'Nova Scotia','NL':'Newfoundland and Labrador','PE':'Prince Edward Island','YT':'Yukon','NT':'Northwest Territories','NU':'Nunavut','remote':'Remote Canada'}
PROVIDERS={'Workopolis':'workopolis.com','Job Bank':'jobbank.gc.ca','Jobillico':'jobillico.com','Wellfound':'wellfound.com','Glassdoor':'glassdoor.ca','ZipRecruiter':'ziprecruiter.com','Eluta':'eluta.ca','Monster':'monster.ca','Talent.com':'talent.com','LinkedIn':'linkedin.com/jobs/view','Indeed':'indeed.com/viewjob','CareerBeacon':'careerbeacon.com','Jobs.ca':'jobs.ca'}
def provinces(job):
 loc=str(job.get('location',''))
 if re.search(r'\b(?:United States|USA|California)\b|,\s*(?:NY|TX|OH|FL|MA|WA|CA)\b',loc,re.I) and not re.search(r'\bCanada\b',loc,re.I):
  return []
 codes=[]
 for code,names in PROVINCES.items():
  if re.search(r'(?:^|[,;/]\s*|\s+-\s+)'+code+r'(?=$|[,;/\s])',loc) or any(re.search(r'\b'+re.escape(n)+r'\b',loc,re.I) for n in names):codes.append(code)
 if job.get('ontario') and 'ON' not in codes:codes.append('ON')
 return codes
def seniority(title):
 s=str(title).casefold()
 if re.search(r'\b(?:director|head of|vice president|vp|chief)\b',s):return 'leadership'
 if re.search(r'\b(?:staff|principal|lead|senior|sr\.?|manager|architect|principal[e]?|sénior)\b',s):return 'senior'
 if re.search(r'\b(?:junior|jr\.?|entry.level|new grad|graduate|intern|co.op|stagiaire|débutant)\b',s):return 'entry'
 if re.search(r'\b(?:intermediate|mid.level|associate|intermédiaire)\b',s):return 'intermediate'
 return 'unspecified'
def provider_names(job):
 return {str(x).casefold() for x in [job.get('source',''),*job.get('source_links',{}),*job.get('also_seen_on',[])]}
def enrich_jobs(jobs):
 for j in jobs:
  j['province_codes']=provinces(j)
  j['seniority_hint']=seniority(j.get('title'))
def normalize_agent_runs(rows):
 # Use recorded executions, never planned queries as search outcomes.
 clean=[];seen=set()
 for r in rows if isinstance(rows,list) else []:
  if not isinstance(r,dict):continue
  try:
   stamp=datetime.fromisoformat(r['completed_at'].replace('Z','+00:00'))
   if not stamp.tzinfo:continue
   key=stamp.astimezone(timezone.utc).isoformat()
  except (KeyError,ValueError,TypeError,AttributeError):continue
  if key in seen:continue
  lanes={}
  for name,counts in (r.get('by_provider') or {}).items() if isinstance(r.get('by_provider'),dict) else []:
   if not isinstance(name,str) or not isinstance(counts,dict):continue
   keys=('queries','checked','new_urls','new_vacancies','reconfirmed','duplicates','rejected')
   if any(type(counts.get(k)) is not int or counts[k]<0 for k in keys):continue
   if counts['new_vacancies']>counts['new_urls'] or sum(counts[k] for k in ('new_urls','reconfirmed','duplicates','rejected'))>counts['checked']:continue
   lanes[name[:80]]={k:counts[k] for k in keys}
  if not lanes:continue
  seen.add(key)
  clean.append(dict(completed_at=key,by_provider=lanes,summary=str(r.get('summary',''))[:300],next_action=str(r.get('next_action',''))[:300],commit=str(r.get('commit',''))[:64]))
 return sorted(clean,key=lambda x:x['completed_at'])[-80:]
def search_learning(runs):
 totals={}
 for r in normalize_agent_runs(runs)[-24:]:
  for p,lane in r['by_provider'].items():
   t=totals.setdefault(p,Counter())
   t.update(lane)
 return {p:dict(v,verified_yield=round(v['new_vacancies']/v['queries'],3) if v['queries'] else None) for p,v in totals.items()}
def planning(jobs,roles,now,agent_runs=None):
 active=[j for j in jobs if j.get('active')]
 by_region={r:0 for r in REGIONS}
 by_role={r:0 for r in roles}
 by_provider={p:0 for p in PROVIDERS}
 for j in active:
  for r in j.get('province_codes',[]):
   if r in by_region:by_region[r]+=1
  if j.get('remote'):by_region['remote']+=1
  if j.get('role') in by_role:by_role[j['role']]+=1
  names=provider_names(j)
  for p in PROVIDERS:
   if p.casefold() in names:by_provider[p]+=1
 # Allocate queries to coverage gaps while rotating all role and region categories.
 slot=int(now.timestamp())//10800
 role_order=sorted(roles,key=lambda r:(by_role[r],r))
 region_order=sorted(REGIONS,key=lambda r:(by_region[r],r))
 # The three territories are low-volume; include them in rotation rather than dominating.
 main_regions=[r for r in region_order if r not in ('YT','NT','NU')]
 queries=[]
 for i,p in enumerate(sorted(PROVIDERS,key=lambda p:(by_provider[p],p))):
  r=role_order[(slot+i)%len(role_order)] if i%2 else role_order[(slot+i)%min(6,len(role_order))]
  regions=region_order if i%5==4 else main_regions
  g=regions[(slot+i*3)%len(regions)]
  aliases={'QC':{'Data Engineer':'ingénieur de données','Data Analyst':'analyste de données','SQL Developer':'développeur SQL','ETL Developer':'développeur ETL','AI Engineer':'développeur IA','AI Implementation Specialist':'spécialiste IA automatisation','AI Business Analyst':'analyste affaires IA','Data Quality Engineer':'qualité des données','PostgreSQL Developer':'développeur PostgreSQL'}}
  term=aliases.get(g,{}).get(r,r)
  queries.append(dict(provider=p,role=r,region=g,query='site:'+PROVIDERS[p]+' "'+term+'" '+REGIONS[g]+' jobs',priority='low coverage' if by_provider[p]<10 else 'rotation'))
 # Official ATS lanes enable compounding coverage via discovered employer boards.
 for i,host in enumerate(('job-boards.greenhouse.io','jobs.ashbyhq.com','jobs.lever.co','jobs.smartrecruiters.com','apply.workable.com','recruitee.com','pinpointhq.com')):
  r=role_order[(slot+i)%len(role_order)]
  queries.append(dict(provider='Employer ATS',role=r,region='remote' if i%2 else 'ON',query='site:'+host+' "'+r+'" '+('Canada remote' if i%2 else 'Ontario Canada'),priority='new employer'))
 # Preserve provider exploration; add a bounded measured-yield lane.
 learning=search_learning(agent_runs or [])
 productive=sorted((p for p,v in learning.items() if p in PROVIDERS and v['queries']>=3 and v['new_vacancies']>0),key=lambda p:(-learning[p]['verified_yield'],by_provider[p],p))
 for n,p in enumerate(productive[:3]):
  r=role_order[(slot+n+3)%len(role_order)]
  g=main_regions[(slot+n+2)%len(main_regions)]
  queries.append(dict(provider=p,role=r,region=g,query='site:'+PROVIDERS[p]+' "'+r+'" '+REGIONS[g]+' hiring',priority='measured yield'))
 return dict(generated_at=now.isoformat(),active_by_region=by_region,active_by_provider=by_provider,active_by_role=by_role,queries=queries,learning=learning)
