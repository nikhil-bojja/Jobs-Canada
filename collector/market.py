"""Official occupational vacancy history; no inferred hires or exact-title counts."""
import csv,io,json,re,zipfile,urllib.request
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/data/market.json'
URL='https://www150.statcan.gc.ca/n1/tbl/csv/14100444-eng.zip'
CODES={'21211':'Data scientists','21221':'Business systems specialists','21222':'Information systems specialists','21223':'Database analysts and data administrators','21231':'Software engineers and designers','21232':'Software developers and programmers','22222':'Information systems testing technicians'}
MAP={'Data Engineer':'21223','Analytics Engineer':'21223','Database Developer':'21223','SQL Developer':'21223','PostgreSQL Developer':'21223','ETL Developer':'21223','Data Quality Engineer':'21222','Data Analyst':'21223','AI Engineer':'21211','Generative AI Engineer':'21231','AI Evaluation Engineer':'22222','AI Quality Analyst':'22222','AI Business Analyst':'21221','AI Implementation Specialist':'21222','AI Solutions Consultant':'21222'}
OUTLOOK={'21211':'Limited','21221':'Limited','21222':'Moderate','21223':'Moderate','21231':'Very limited'}
def read_history():
 with urllib.request.urlopen(URL,timeout=90) as r: raw=r.read()
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  name=next(n for n in z.namelist() if n.endswith('.csv') and 'MetaData' not in n)
  rows=csv.DictReader(io.TextIOWrapper(z.open(name),encoding='utf-8-sig'))
  result={}
  for row in rows:
   geo=row.get('GEO','')
   if geo not in ('Ontario','Canada'):continue
   code=next((c for c in CODES if any(re.search(r'(?<!\d)'+c+r'(?!\d)',str(v)) for k,v in row.items() if 'occupation' in k.lower() or 'classification' in k.lower())),None)
   if not code:continue
   measure=' '.join(str(v) for k,v in row.items() if k not in ('REF_DATE','GEO','VALUE') and ('statistic' in k.lower() or 'measure' in k.lower() or 'vacanc' in k.lower() or 'wage' in k.lower() or 'characteristic' in k.lower())).lower()
   if 'hourly wage' in measure: field='wage'
   elif 'vacanc' in measure and 'rate' not in measure:field='vacancies'
   else:continue
   try:value=float(row['VALUE'])
   except (ValueError,TypeError):continue
   q=row['REF_DATE']; result.setdefault(geo,{}).setdefault(code,{}).setdefault(q,{})[field]=value
  if not result:raise ValueError('No matching government records; CSV columns: '+str(rows.fieldnames))
  return {g:{c:dict(sorted(q.items())[-5:]) for c,q in codes.items()} for g,codes in result.items()}
def main():
 prior=json.loads(OUT.read_text()) if OUT.exists() else {}
 data=dict(source=URL,source_page='https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410044401',outlook_source='https://www.jobbank.gc.ca/outlookreport/location/on',cops_source='https://open.canada.ca/data/en/dataset/e80851b8-de68-43bd-a85c-c72e1b3a3890',codes=CODES,role_map=MAP,outlook=OUTLOOK,outlook_period='2025–2027',updated_at=datetime.now(timezone.utc).isoformat(),history=prior.get('history',{}))
 try:
  data['history']=read_history();data['history_status']='ok'
 except Exception as e:
  data['history_status']='error: '+str(e)[:300]
 OUT.parent.mkdir(parents=True,exist_ok=True);OUT.write_text(json.dumps(data,ensure_ascii=False))
 print(data['history_status'],list(data['history']))
if __name__=='__main__':main()
