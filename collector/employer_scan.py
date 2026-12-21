"""Bounded employer-career discovery. No login, CAPTCHA bypass or search-result scraping."""
import json, re, hashlib, html, time, socket, ipaddress, urllib.request, urllib.error, urllib.parse, urllib.robotparser
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
SEEDS=ROOT/'collector/employer_seeds.json'
STATE=ROOT/'docs/data/employers.json'
UA='CanadaCareerRadar/1.0 (+https://nikhil-bojja.github.io/Jobs-Canada/)'
CAREER=re.compile(r'\b(?:career[s]?|job[s]?|vacanc(?:y|ies)|emploi[s]?|carri[eè]re[s]?|join (?:us|our team)|work (?:with|for) us|opportunit(?:y|ies)|open positions)\b',re.I)
ATS={'boards.greenhouse.io':'greenhouse','job-boards.greenhouse.io':'greenhouse','jobs.lever.co':'lever','jobs.ashbyhq.com':'ashby','jobs.smartrecruiters.com':'smartrecruiters'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
OPENER=urllib.request.build_opener(NoRedirect)
@lru_cache(maxsize=4096)
def public_host(host):
 try:return bool(host and all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(host,None,type=socket.SOCK_STREAM)))
 except (OSError,ValueError):return False
def safe_url(url):
 p=urllib.parse.urlsplit(url)
 return p.scheme in ('http','https') and not p.username and not p.password and p.port in (None,80,443) and public_host(p.hostname)
def encoded_url(url):
 # Quote non-ASCII paths/query values, not the scheme or host; preserve escapes.
 p=urllib.parse.urlsplit(url)
 return urllib.parse.urlunsplit((p.scheme,p.netloc,urllib.parse.quote(p.path,safe="/%:@!$&'()*+,;=-._~"),urllib.parse.quote(p.query,safe="=&%:/?+@!$'()*;,[-]._~"),''))
def raw(url):
 if not safe_url(url):raise ValueError('nonpublic or unsupported URL')
 with OPENER.open(urllib.request.Request(encoded_url(url),headers={'User-Agent':UA,'Accept':'text/html,application/xhtml+xml,application/json,text/plain'}),timeout=7) as r:
  return r.read(2_000_000).decode(r.headers.get_content_charset() or 'utf-8','replace')
@lru_cache(maxsize=4096)
def robots(origin):
 rp=urllib.robotparser.RobotFileParser()
 try:rp.parse(raw(origin+'/robots.txt').splitlines())
 except urllib.error.HTTPError as e:
  if e.code in (404,410):rp.parse(['User-agent: *','Disallow:'])
  else:rp.parse(['User-agent: *','Disallow: /'])
 except Exception:rp.parse(['User-agent: *','Disallow: /'])
 return rp
def read(url):
 for _ in range(5):
  if not safe_url(url):raise ValueError('unsafe URL')
  p=urllib.parse.urlsplit(url);origin=p.scheme+'://'+p.netloc
  rp=robots(origin)
  if not rp.can_fetch(UA,url):raise PermissionError('robots.txt blocks automated reading')
  delay=rp.crawl_delay('CanadaCareerRadar') or rp.crawl_delay('*') or 0
  if delay>2:raise PermissionError('crawl delay exceeds scan budget')
  time.sleep(max(.3,delay))
  try:return url,raw(url)
  except urllib.error.HTTPError as e:
   if e.code not in (301,302,303,307,308) or not e.headers.get('Location'):raise
   url=urllib.parse.urljoin(url,e.headers['Location'])
 raise ValueError('too many redirects')
class Page(HTMLParser):
 def __init__(self,source):
  super().__init__(convert_charrefs=True);self.links=[];self.ld=[];self.a=None;self.script=False;self.buffer=[];self.feed(source)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a':self.a=[a.get('href',''),[]]
  if tag=='script' and 'ld+json' in a.get('type',''):self.script=True;self.buffer=[]
 def handle_data(self,data):
  if self.a:self.a[1].append(data)
  if self.script:self.buffer.append(data)
 def handle_endtag(self,tag):
  if tag=='a' and self.a:self.links.append((self.a[0],' '.join(self.a[1]).strip()));self.a=None
  if tag=='script' and self.script:
   self.script=False
   try:self.ld.append(json.loads(''.join(self.buffer)))
   except (ValueError,TypeError):pass
def objects(node):
 if isinstance(node,list):
  for n in node:yield from objects(n)
 elif isinstance(node,dict):
  if 'JobPosting' in (node.get('@type') if isinstance(node.get('@type'),list) else [node.get('@type')]):yield node
  if '@graph' in node:yield from objects(node['@graph'])
  if 'mainEntity' in node:yield from objects(node['mainEntity'])
def texts(value):
 if isinstance(value,str):return value
 if isinstance(value,list):return '; '.join(texts(v) for v in value)
 if isinstance(value,dict):return ', '.join(filter(None,(texts(value[k]) for k in ('name','addressLocality','addressRegion','addressCountry') if k in value)))
 return ''
def locations(j):
 loc=j.get('jobLocation') or []
 if isinstance(loc,dict):loc=[loc]
 out=[]
 for x in loc:
  if isinstance(x,dict):out.append(texts(x.get('address') or x))
 remote=str(j.get('jobLocationType','')).upper()=='TELECOMMUTE'
 restrictions=texts(j.get('applicantLocationRequirements'))
 if remote and restrictions:out.append('Remote — '+restrictions)
 return '; '.join(filter(None,out)),remote
def ats(url):
 p=urllib.parse.urlsplit(url);bits=p.path.strip('/').split('/')
 if p.hostname in ATS and bits[0] and re.fullmatch(r'[a-zA-Z0-9_-]+',bits[0]):return ATS[p.hostname],bits[0]
 return None
def same_site(base,target):
 a=(urllib.parse.urlsplit(base).hostname or '').removeprefix('www.')
 b=(urllib.parse.urlsplit(target).hostname or '').removeprefix('www.')
 return a==b or b.endswith('.'+a) or a.endswith('.'+b)
def canonical(url):return urllib.parse.urldefrag(url)[0]
def employer_scan(row,board,role,canadian,clean,GTA,ONTARIO,SKILLS):
 name=row['company'];start=row.get('career_url') or row['url'];key='employer:'+hashlib.sha256(name.casefold().encode()).hexdigest()[:16]
 jobs=[];seen=set();errors=[];career_url=None;processed=0;matches=0
 # Only follow explicitly linked career pages and relevant individual posting links.
 queue=[(start,0)];end=time.monotonic()+40
 try:
  while queue and processed<8 and time.monotonic()<end:
   url,depth=queue.pop(0);url=canonical(url)
   if url in seen:continue
   seen.add(url);processed+=1
   adapter=ats(url)
   if adapter:
    j,h=board([name,*adapter])
    if h['status']=='ok' or h['status']=='partial':
     career_url=url
     for x in j:x['board']=key;jobs.append(x)
     if h['status']=='partial':errors.append(h.get('error','partial ATS response'))
     return jobs,dict(company=name,board=key,status='partial' if errors else 'ok',matches=len(jobs),**({'error':'; '.join(errors)[:180]} if errors else {})),dict(row,career_url=career_url,status='partial' if errors else 'ok',matches=len(jobs),checked_at=datetime.now(timezone.utc).isoformat())
    errors.append(h.get('error','ATS unavailable'));continue
   try:final,source=read(url)
   except Exception as e:
    errors.append(str(e)[:100])
    # An obsolete cached career URL should not permanently strand the employer.
    if depth==0 and url!=row['url'] and isinstance(e,urllib.error.HTTPError) and e.code in (404,410):
     row=dict(row);row.pop('career_url',None);queue.append((row['url'],0))
    continue
   page=Page(source)
   if depth>0 or CAREER.search(urllib.parse.urlsplit(final).path) or CAREER.search(urllib.parse.urlsplit(final).hostname or ''):career_url=final
   for node in page.ld:
    for j in objects(node):
     title=clean(j.get('title') or j.get('name') or '');r=role(title)
     loc,remote=locations(j)
     # ISO-2 country code is allowed only in structured address context.
     loc=re.sub(r',\s*CA(?=;|$)',', Canada',loc)
     if loc=='CA':loc='Canada'
     if not r or not canadian(loc):continue
     until=j.get('validThrough')
     if until:
      try:
       exp=datetime.fromisoformat(str(until).replace('Z','+00:00')).date()
       if exp<datetime.now(timezone.utc).date():continue
      except ValueError:pass
     link=urllib.parse.urljoin(final,j.get('url') or final)
     if not link.startswith('https://') or not same_site(final,link):continue
     desc=clean(j.get('description') or '');company=name
     ident=hashlib.sha256((company.lower()+'|'+title.lower()+'|'+loc.lower()).encode()).hexdigest()[:24]
     jobs.append(dict(id=ident,title=title,role=r,company=company,location=loc,url=link,source='Official career page',board=key,posted_at=j.get('datePosted'),skills=[s for s in SKILLS if re.search(r'\b'+re.escape(s)+r'\b',desc,re.I)],gta=bool(re.search(GTA,loc,re.I)),ontario=bool(re.search(ONTARIO,loc,re.I)),remote=remote or 'remote' in loc.lower(),deadline=until))
   if depth>=2:continue
   links=[]
   for href,label in page.links:
    target=canonical(urllib.parse.urljoin(final,href))
    if not target.startswith('https://') or target in seen:continue
    adapter=ats(target)
    if adapter:links.append((0,target));continue
    if not same_site(final,target):continue
    if role(label) or role(urllib.parse.unquote(urllib.parse.urlsplit(target).path).replace('-',' ')):links.append((1,target))
    elif CAREER.search(label) or CAREER.search(urllib.parse.urlsplit(target).path):links.append((2,target))
   for _,target in sorted(set(links))[:6]:
    if target not in seen and len(queue)<12:queue.append((target,depth+1))
  if queue:errors.append('bounded page/time limit reached')
  # No structured jobs found is not a verified zero: JavaScript-only sites may hide listings.
  status='partial' if jobs else 'unparsed' if career_url else 'error'
  message='; '.join(errors)[:180] or ('No supported job data exposed in inspected pages' if not jobs else 'Bounded public-page scan; not an exhaustive listing feed')
  return jobs,dict(company=name,board=key,status=status,matches=len(jobs),**({'error':message} if status!='ok' else {})),dict(row,career_url=career_url,status=status,matches=len(jobs),checked_at=datetime.now(timezone.utc).isoformat(),note=message)
 except Exception as e:return [],dict(company=name,board=key,status='error',error=str(e)[:180]),dict(row,status='error',checked_at=datetime.now(timezone.utc).isoformat())
def eligible_for_scan(row,now):
 # Respect restrictions and rate limits; recheck failed/unparsed sites less often.
 try:checked=datetime.fromisoformat(row.get('checked_at','').replace('Z','+00:00'))
 except (ValueError,TypeError):return True
 if not checked.tzinfo:checked=checked.replace(tzinfo=timezone.utc)
 note=str(row.get('note','')).lower()
 if any(x in note for x in ('robots.txt','403','429','crawl delay')):delay=timedelta(days=7)
 elif row.get('status')=='error':delay=timedelta(days=2)
 elif row.get('status')=='unparsed':delay=timedelta(days=2)
 else:return True
 return now-checked>=delay
def scan(board,role,canadian,clean,GTA,ONTARIO,SKILLS):
 seeds=json.loads(SEEDS.read_text());old=json.loads(STATE.read_text()) if STATE.exists() else {}
 prior={r['company'].casefold():r for r in old.get('employers',[])}
 rows=[]
 for r in seeds:
  p=prior.get(r['company'].casefold(),{})
  rows.append(dict(r,**{k:v for k,v in p.items() if k not in ('company','url','origin','priority')}))
 # Rotate least recently checked first; prioritize explicitly researched URLs at equal age.
 rows.sort(key=lambda r:(r.get('checked_at',''),not r.get('priority',False),r['company'].casefold()))
 core={'rbc','td','bmo','scotiabank','cibc','manulife','canada life','intact','bell','telus','rogers','cgi','accenture','amazon','microsoft','google','ibm','deloitte','ey','kpmg','pwc','cognizant','shopify','national bank','sun life','desjardins','thomson reuters','loblaw','canadian tire','walmart canada'}
 eligible=[r for r in rows if eligible_for_scan(r,datetime.now(timezone.utc))]
 core_rows=[r for r in eligible if r['company'].casefold() in core]
 batch=core_rows+[r for r in eligible if r['company'].casefold() not in core][:200]
 with ThreadPoolExecutor(max_workers=24) as pool:
  results=list(pool.map(lambda r:employer_scan(r,board,role,canadian,clean,GTA,ONTARIO,SKILLS),batch))
 updates={r['company'].casefold():r for _,_,r in results}
 rows=[updates.get(r['company'].casefold(),r) for r in rows]
 state=dict(updated_at=datetime.now(timezone.utc).isoformat(),candidate_count=len(rows),checked_count=sum(bool(r.get('checked_at')) for r in rows),career_pages_found=sum(bool(r.get('career_url')) for r in rows),working_sources=sum(r.get('status')=='ok' for r in rows),deferred_sources=len(rows)-len(eligible),scanned_this_run=len(batch),employers=rows)
 STATE.parent.mkdir(parents=True,exist_ok=True);STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2))
 print('Employer directory: '+str({k:v for k,v in state.items() if k!='employers'}))
 return [(j,h) for j,h,_ in results]
()*;,[-]._~"),''))
def raw(url):
 if not safe_url(url):raise ValueError('nonpublic or unsupported URL')
 with OPENER.open(urllib.request.Request(encoded_url(url),headers={'User-Agent':UA,'Accept':'text/html,application/xhtml+xml,application/json,text/plain'}),timeout=7) as r:
  return r.read(2_000_000).decode(r.headers.get_content_charset() or 'utf-8','replace')
@lru_cache(maxsize=4096)
def robots(origin):
 rp=urllib.robotparser.RobotFileParser()
 try:rp.parse(raw(origin+'/robots.txt').splitlines())
 except urllib.error.HTTPError as e:
  if e.code in (404,410):rp.parse(['User-agent: *','Disallow:'])
  else:rp.parse(['User-agent: *','Disallow: /'])
 except Exception:rp.parse(['User-agent: *','Disallow: /'])
 return rp
def read(url):
 for _ in range(5):
  if not safe_url(url):raise ValueError('unsafe URL')
  p=urllib.parse.urlsplit(url);origin=p.scheme+'://'+p.netloc
  rp=robots(origin)
  if not rp.can_fetch(UA,url):raise PermissionError('robots.txt blocks automated reading')
  delay=rp.crawl_delay('CanadaCareerRadar') or rp.crawl_delay('*') or 0
  if delay>2:raise PermissionError('crawl delay exceeds scan budget')
  time.sleep(max(.3,delay))
  try:return url,raw(url)
  except urllib.error.HTTPError as e:
   if e.code not in (301,302,303,307,308) or not e.headers.get('Location'):raise
   url=urllib.parse.urljoin(url,e.headers['Location'])
 raise ValueError('too many redirects')
class Page(HTMLParser):
 def __init__(self,source):
  super().__init__(convert_charrefs=True);self.links=[];self.ld=[];self.a=None;self.script=False;self.buffer=[];self.feed(source)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a':self.a=[a.get('href',''),[]]
  if tag=='script' and 'ld+json' in a.get('type',''):self.script=True;self.buffer=[]
 def handle_data(self,data):
  if self.a:self.a[1].append(data)
  if self.script:self.buffer.append(data)
 def handle_endtag(self,tag):
  if tag=='a' and self.a:self.links.append((self.a[0],' '.join(self.a[1]).strip()));self.a=None
  if tag=='script' and self.script:
   self.script=False
   try:self.ld.append(json.loads(''.join(self.buffer)))
   except (ValueError,TypeError):pass
def objects(node):
 if isinstance(node,list):
  for n in node:yield from objects(n)
 elif isinstance(node,dict):
  if 'JobPosting' in (node.get('@type') if isinstance(node.get('@type'),list) else [node.get('@type')]):yield node
  if '@graph' in node:yield from objects(node['@graph'])
  if 'mainEntity' in node:yield from objects(node['mainEntity'])
def texts(value):
 if isinstance(value,str):return value
 if isinstance(value,list):return '; '.join(texts(v) for v in value)
 if isinstance(value,dict):return ', '.join(filter(None,(texts(value[k]) for k in ('name','addressLocality','addressRegion','addressCountry') if k in value)))
 return ''
def locations(j):
 loc=j.get('jobLocation') or []
 if isinstance(loc,dict):loc=[loc]
 out=[]
 for x in loc:
  if isinstance(x,dict):out.append(texts(x.get('address') or x))
 remote=str(j.get('jobLocationType','')).upper()=='TELECOMMUTE'
 restrictions=texts(j.get('applicantLocationRequirements'))
 if remote and restrictions:out.append('Remote — '+restrictions)
 return '; '.join(filter(None,out)),remote
def ats(url):
 p=urllib.parse.urlsplit(url);bits=p.path.strip('/').split('/')
 if p.hostname in ATS and bits[0] and re.fullmatch(r'[a-zA-Z0-9_-]+',bits[0]):return ATS[p.hostname],bits[0]
 return None
def same_site(base,target):
 a=(urllib.parse.urlsplit(base).hostname or '').removeprefix('www.')
 b=(urllib.parse.urlsplit(target).hostname or '').removeprefix('www.')
 return a==b or b.endswith('.'+a) or a.endswith('.'+b)
def canonical(url):return urllib.parse.urldefrag(url)[0]
def employer_scan(row,board,role,canadian,clean,GTA,ONTARIO,SKILLS):
 name=row['company'];start=row.get('career_url') or row['url'];key='employer:'+hashlib.sha256(name.casefold().encode()).hexdigest()[:16]
 jobs=[];seen=set();errors=[];career_url=None;processed=0;matches=0
 # Only follow explicitly linked career pages and relevant individual posting links.
 queue=[(start,0)];end=time.monotonic()+40
 try:
  while queue and processed<8 and time.monotonic()<end:
   url,depth=queue.pop(0);url=canonical(url)
   if url in seen:continue
   seen.add(url);processed+=1
   adapter=ats(url)
   if adapter:
    j,h=board([name,*adapter])
    if h['status']=='ok' or h['status']=='partial':
     career_url=url
     for x in j:x['board']=key;jobs.append(x)
     if h['status']=='partial':errors.append(h.get('error','partial ATS response'))
     return jobs,dict(company=name,board=key,status='partial' if errors else 'ok',matches=len(jobs),**({'error':'; '.join(errors)[:180]} if errors else {})),dict(row,career_url=career_url,status='partial' if errors else 'ok',matches=len(jobs),checked_at=datetime.now(timezone.utc).isoformat())
    errors.append(h.get('error','ATS unavailable'));continue
   try:final,source=read(url)
   except Exception as e:errors.append(str(e)[:100]);continue
   page=Page(source)
   if depth>0 or CAREER.search(urllib.parse.urlsplit(final).path) or CAREER.search(urllib.parse.urlsplit(final).hostname or ''):career_url=final
   for node in page.ld:
    for j in objects(node):
     title=clean(j.get('title') or j.get('name') or '');r=role(title)
     loc,remote=locations(j)
     # ISO-2 country code is allowed only in structured address context.
     loc=re.sub(r',\s*CA(?=;|$)',', Canada',loc)
     if loc=='CA':loc='Canada'
     if not r or not canadian(loc):continue
     until=j.get('validThrough')
     if until:
      try:
       exp=datetime.fromisoformat(str(until).replace('Z','+00:00')).date()
       if exp<datetime.now(timezone.utc).date():continue
      except ValueError:pass
     link=urllib.parse.urljoin(final,j.get('url') or final)
     if not link.startswith('https://') or not same_site(final,link):continue
     desc=clean(j.get('description') or '');company=name
     ident=hashlib.sha256((company.lower()+'|'+title.lower()+'|'+loc.lower()).encode()).hexdigest()[:24]
     jobs.append(dict(id=ident,title=title,role=r,company=company,location=loc,url=link,source='Official career page',board=key,posted_at=j.get('datePosted'),skills=[s for s in SKILLS if re.search(r'\b'+re.escape(s)+r'\b',desc,re.I)],gta=bool(re.search(GTA,loc,re.I)),ontario=bool(re.search(ONTARIO,loc,re.I)),remote=remote or 'remote' in loc.lower(),deadline=until))
   if depth>=2:continue
   links=[]
   for href,label in page.links:
    target=canonical(urllib.parse.urljoin(final,href))
    if not target.startswith('https://') or target in seen:continue
    adapter=ats(target)
    if adapter:links.append((0,target));continue
    if not same_site(final,target):continue
    if role(label) or role(urllib.parse.unquote(urllib.parse.urlsplit(target).path).replace('-',' ')):links.append((1,target))
    elif CAREER.search(label) or CAREER.search(urllib.parse.urlsplit(target).path):links.append((2,target))
   for _,target in sorted(set(links))[:6]:
    if target not in seen and len(queue)<12:queue.append((target,depth+1))
  if queue:errors.append('bounded page/time limit reached')
  # No structured jobs found is not a verified zero: JavaScript-only sites may hide listings.
  status='partial' if jobs else 'unparsed' if career_url else 'error'
  message='; '.join(errors)[:180] or ('No supported job data exposed in inspected pages' if not jobs else 'Bounded public-page scan; not an exhaustive listing feed')
  return jobs,dict(company=name,board=key,status=status,matches=len(jobs),**({'error':message} if status!='ok' else {})),dict(row,career_url=career_url,status=status,matches=len(jobs),checked_at=datetime.now(timezone.utc).isoformat(),note=message)
 except Exception as e:return [],dict(company=name,board=key,status='error',error=str(e)[:180]),dict(row,status='error',checked_at=datetime.now(timezone.utc).isoformat())
def scan(board,role,canadian,clean,GTA,ONTARIO,SKILLS):
 seeds=json.loads(SEEDS.read_text());old=json.loads(STATE.read_text()) if STATE.exists() else {}
 prior={r['company'].casefold():r for r in old.get('employers',[])}
 rows=[]
 for r in seeds:
  p=prior.get(r['company'].casefold(),{})
  rows.append(dict(r,**{k:v for k,v in p.items() if k not in ('company','url','origin','priority')}))
 # Rotate least recently checked first; prioritize explicitly researched URLs at equal age.
 rows.sort(key=lambda r:(r.get('checked_at',''),not r.get('priority',False),r['company'].casefold()))
 core={'rbc','td','bmo','scotiabank','cibc','manulife','canada life','intact','bell','telus','rogers','cgi','accenture','amazon','microsoft','google','ibm','deloitte','ey','kpmg','pwc','cognizant','shopify','national bank','sun life','desjardins','thomson reuters','loblaw','canadian tire','walmart canada'}
 core_rows=[r for r in rows if r['company'].casefold() in core]
 batch=core_rows+[r for r in rows if r['company'].casefold() not in core][:200]
 with ThreadPoolExecutor(max_workers=24) as pool:
  results=list(pool.map(lambda r:employer_scan(r,board,role,canadian,clean,GTA,ONTARIO,SKILLS),batch))
 updates={r['company'].casefold():r for _,_,r in results}
 rows=[updates.get(r['company'].casefold(),r) for r in rows]
 state=dict(updated_at=datetime.now(timezone.utc).isoformat(),candidate_count=len(rows),checked_count=sum(bool(r.get('checked_at')) for r in rows),career_pages_found=sum(bool(r.get('career_url')) for r in rows),working_sources=sum(r.get('status')=='ok' for r in rows),employers=rows)
 STATE.parent.mkdir(parents=True,exist_ok=True);STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2))
 print('Employer directory: '+str({k:v for k,v in state.items() if k!='employers'}))
 return [(j,h) for j,h,_ in results]
