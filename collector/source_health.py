"""Source-level learning from observed collection attempts, with bounded cooldowns."""
from datetime import datetime, timezone, timedelta
import re

def timestamp(value):
 try:
  d=datetime.fromisoformat(str(value).replace('Z','+00:00'))
  return d if d.tzinfo else None
 except (ValueError,TypeError):return None

def source_key(src):
 return src[1]+':'+src[2]

def failure_kind(h):
 if h.get('status')=='ok':return 'working'
 if h.get('status')=='partial':return 'partial'
 s=str(h.get('error','')).casefold()
 if re.search(r'\b(?:401|403)\b|robots.txt|crawl delay',s):return 'restricted'
 if re.search(r'\b429\b',s):return 'rate_limited'
 if re.search(r'\b(?:404|410)\b',s):return 'obsolete'
 if h.get('status')=='unparsed':return 'unsupported'
 return 'temporary'

def observe(previous,h,now):
 old=previous or {}
 kind=failure_kind(h)
 consecutive=0 if kind=='working' else int(old.get('consecutive_failures',0))+1
 # A partial response supplies useful evidence, but is not an exhaustive success.
 if kind=='partial':consecutive=0
 delay={'restricted':168,'rate_limited':24,'obsolete':24 if consecutive<3 else 72,'unsupported':48,'temporary':min(24,3*2**min(consecutive-1,3)) if consecutive else 0}.get(kind,0)
 retry=timestamp(h.get('retry_after'))
 due=now+timedelta(hours=delay)
 if retry and retry>due:due=retry
 return dict(company=h.get('company') or old.get('company','Unknown'),board=h['board'],kind=kind,status=h.get('status'),attempts=int(old.get('attempts',0))+1,successful=int(old.get('successful',0))+(kind=='working'),consecutive_failures=consecutive,last_attempt=now.isoformat(),last_success=now.isoformat() if kind=='working' else old.get('last_success'),next_eligible=due.isoformat(),matches=h.get('matches'),error=str(h.get('error',''))[:180],first_observed=old.get('first_observed') or now.isoformat())

def prepare(sources,previous,now):
 registry=dict(previous.get('source_memory') or {})
 # Bootstrap only from a previously recorded attempt, never invent history.
 stamp=timestamp(previous.get('updated_at'))
 keys={source_key(x) for x in sources}
 if stamp:
  for h in previous.get('sources',[]):
   k=h.get('board')
   if k in keys and k not in registry:registry[k]=observe(None,h,stamp)
 due=[];deferred=[]
 seen=set()
 for src in sources:
  k=source_key(src)
  if k in seen:continue
  seen.add(k)
  entry=registry.get(k)
  next_at=timestamp((entry or {}).get('next_eligible'))
  if next_at and next_at>now:deferred.append(k)
  else:due.append(src)
 return registry,due,deferred

def update(registry,attempts,sources,deferred,now):
 registry=dict(registry)
 recovered=[];new=[];seen=set()
 for h in attempts:
  k=h['board']
  if k in seen:continue
  seen.add(k)
  old=registry.get(k)
  new_entry=observe(old,h,now)
  if not old:new.append(k)
  elif old.get('kind') not in ('working','partial') and new_entry['kind']=='working':recovered.append(k)
  registry[k]=new_entry
 keys={source_key(s) for s in sources}
 # Include only configured direct feeds in the summary; preserve registry history.
 current=[registry[k] for k in sorted(keys) if k in registry]
 categories={}
 for r in current:categories[r['kind']]=categories.get(r['kind'],0)+1
 # Search for replacement boards only through official public career discovery.
 repairs=[r for r in current if r['kind'] in ('obsolete','unsupported')]
 repairs.sort(key=lambda r:(r.get('last_attempt',''),r['company'],r['board']))
 slot=int(now.timestamp())//10800
 rotated=repairs[slot%len(repairs):]+repairs[:slot%len(repairs)] if repairs else []
 selected=[];companies=set()
 for r in rotated:
  k=r['company'].casefold()
  if k in companies:continue
  companies.add(k);selected.append(dict(company=r['company'],board=r['board'],reason=r['kind'],query='"'+r['company']+'" official careers Canada data engineer AI jobs'))
  if len(selected)>=4:break
 summary=dict(configured=len(keys),attempted=len(seen),deferred=len(deferred),newly_observed=new,recovered=recovered,by_kind=categories,repair_queries=selected,feeds=current)
 return registry,summary
