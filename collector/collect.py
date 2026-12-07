import json,re,html,hashlib,urllib.request
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/data/jobs.json'
ROLES=['Data Engineer','Analytics Engineer','Database Developer','SQL Developer','PostgreSQL Developer','ETL Developer','Data Quality Engineer','Data Analyst','AI Engineer','Generative AI Engineer','AI Evaluation Engineer','AI Quality Analyst','AI Business Analyst','AI Implementation Specialist','AI Solutions Consultant']
ALIASES={'Data Engineer':['data engineering','big data engineer'],'AI Engineer':['machine learning engineer','ml engineer','applied ai engineer'],'Generative AI Engineer':['genai engineer','llm engineer'],'AI Evaluation Engineer':['ai evaluator','llm evaluation engineer'],'Database Developer':['database engineer'],'PostgreSQL Developer':['postgres developer'],'ETL Developer':['etl engineer'],'AI Solutions Consultant':['ai solutions architect'],'Data Quality Engineer':['data quality analyst']}
GTA=r'toronto|mississauga|brampton|markham|vaughan|oakville|scarborough|north york|richmond hill|etobicoke|burlington|milton|pickering|ajax|oshawa'
CAN=r'\b(?:canada|canadian|ontario|quebec|québec|british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick|newfoundland|vancouver|burnaby|calgary|edmonton|montreal|montréal|ottawa|waterloo|kitchener|winnipeg|halifax|victoria|'+GTA+r')\b'
SKILLS=['Python','SQL','PostgreSQL','Spark','Snowflake','Databricks','dbt','Airflow','AWS','Azure','GCP','Power BI','Tableau','ETL','RAG','LangChain','PyTorch','TensorFlow','LLM','Docker','Kubernetes','Excel']
def role(title):
 for r in sorted(ROLES,key=len,reverse=True):
  if any(re.search(r'\b'+re.escape(a)+r'\b',title,re.I) for a in [r]+ALIASES.get(r,[])):return r
def canadian(loc):return bool(re.search(CAN,loc,re.I))
def clean(s):return re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',html.unescape(s or ''))).strip()
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'CanadaCareerRadar/1.0','Accept':'application/json'}),timeout=20) as r:return json.load(r)
def board(src):
 company,typ,slug=src
 try:
  if typ=='greenhouse': entries=fetch('https://boards-api.greenhouse.io/v1/boards/'+slug+'/jobs?content=true')['jobs']
  elif typ=='ashby': entries=fetch('https://api.ashbyhq.com/posting-api/job-board/'+slug)['jobs']
  else: entries=fetch('https://api.lever.co/v0/postings/'+slug+'?mode=json&limit=300')
  jobs=[]
  for j in entries:
   if typ=='greenhouse':title=j['title'];loc=(j.get('location') or {}).get('name','');url=j.get('absolute_url');desc=j.get('content');posted=None
   elif typ=='ashby':title=j['title'];loc=j.get('location','');url=j.get('jobUrl');desc=j.get('descriptionPlain');posted=j.get('publishedAt')
   else:title=j['text'];loc='; '.join((j.get('categories') or {}).get('allLocations') or [(j.get('categories') or {}).get('location','')]);url=j.get('hostedUrl');desc=j.get('descriptionPlain');posted=datetime.fromtimestamp(j['createdAt']/1000,timezone.utc).isoformat() if j.get('createdAt') else None
   r=role(title)
   if not r or not canadian(loc) or not url or not url.startswith('https://'):continue
   d=clean(desc);key=hashlib.sha256((company.lower()+'|'+title.lower()+'|'+loc.lower()).encode()).hexdigest()[:24]
   jobs.append(dict(id=key,title=title,role=r,company=company,location=loc,url=url,source=typ,board=typ+':'+slug,posted_at=posted,skills=[s for s in SKILLS if re.search(r'\b'+re.escape(s)+r'\b',d,re.I)],gta=bool(re.search(GTA,loc,re.I)),remote='remote' in loc.lower() or bool(j.get('isRemote'))))
  return jobs,dict(company=company,board=typ+':'+slug,status='ok',matches=len(jobs))
 except Exception as e:return [],dict(company=company,board=typ+':'+slug,status='error',error=str(e)[:180])
def main():
 now=datetime.now(timezone.utc);stamp=now.isoformat()
 sources=json.loads((ROOT/'collector/sources.json').read_text())
 previous=json.loads(OUT.read_text()) if OUT.exists() else {'jobs':[]}
 old={j['id']:j for j in previous['jobs']}
 with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(board,sources))
 health=[h for _,h in results];good={h['board'] for h in health if h['status']=='ok'}
 found={}
 for jobs,_ in results:
  for j in jobs:
   j.update(first_seen=old.get(j['id'],{}).get('first_seen',stamp),last_seen=stamp,active=True);found[j['id']]=j
 for k,j in old.items():
  if k not in found and datetime.fromisoformat(j['first_seen'])>now-timedelta(days=120):
   if j.get('board') in good:j['active']=False
   found[k]=j
 OUT.parent.mkdir(parents=True,exist_ok=True)
 OUT.write_text(json.dumps(dict(updated_at=stamp,last_success=stamp if good else previous.get('last_success'),sources=health,jobs=list(found.values())),ensure_ascii=False))
 print(f'{len(good)}/{len(sources)} sources successful; {sum(j["active"] for j in found.values())} active jobs')
if __name__=='__main__':main()
