'use strict';
(function(root){
 const aliases=new Map([
 ['royal bank of canada','rbc'],['rbc royal bank','rbc'],['bmo financial group','bmo'],['bank of montreal','bmo'],['td bank','td'],['td bank group','td'],['toronto dominion bank','td'],['the toronto dominion bank','td'],['bank of nova scotia','scotiabank'],['the bank of nova scotia','scotiabank'],['canadian imperial bank of commerce','cibc'],['manulife financial corporation','manulife'],['manulife financial','manulife'],['sun life financial','sun life'],['autotrader ca','autotrader'],['the home depot canada','home depot canada'],['ey canada','ey'],['deloitte canada','deloitte'],['tata consultancy services','tcs']]);
 function key(name){const n=String(name||'Unknown employer').normalize('NFKC').toLowerCase().replace(/&/g,' and ').replace(/[^\p{L}\p{N}]+/gu,' ').trim();return aliases.get(n)||n||'unknown employer'}
 function timestamp(v){if(typeof v==='number')return Number.isFinite(v)?v:null;if(typeof v!=='string'||!v.trim())return null;const x=Date.parse(v);return Number.isFinite(x)?x:null}
 function inPeriod(v,asOf,days){const t=timestamp(v);return t!==null&&t<=asOf&&t>asOf-days*86400000}
 function countBy(rows,fn){const m=new Map();for(const j of rows){const k=fn(j);if(k)m.set(k,(m.get(k)||0)+1)}return [...m].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]))}
 const DAY=86400000;
 function uniqueJobs(jobs){const seen=new Set();return (Array.isArray(jobs)?jobs:[]).filter(j=>j&&j.id&&!j.duplicate_of&&!seen.has(j.id)&&(seen.add(j.id),true))}
 function regionJobs(jobs,region){return uniqueJobs(jobs).filter(j=>region==='all'||(region==='ontario'?j.ontario===true:region==='gta'?j.gta===true:region==='remote'?j.remote===true:(j.province_codes||[]).includes(region)))}
 function historyInfo(feed,now=Date.now()){
  const asOf=timestamp(feed.updated_at), candidates=uniqueJobs(feed.jobs).map(j=>timestamp(j.first_seen)).filter(t=>t!==null&&asOf!==null&&t<=asOf);
  const persisted=timestamp(feed.history_started_at);if(persisted!==null&&asOf!==null&&persisted<=asOf)candidates.push(persisted);
  const start=candidates.length?Math.min(...candidates):null;
  const lastSuccess=timestamp(feed.last_success);
  const ageHours=asOf===null?null:Math.max(0,(now-asOf)/3600000);
  return {asOf,start,lastSuccess,ageHours,stale:ageHours===null||ageHours>4,spanDays:start===null||asOf===null?null:Math.max(0,(asOf-start)/DAY)};
 }
 function periodStats(jobs,asOf,start,days){
  const rows=uniqueJobs(jobs), n=asOf===null?null:rows.filter(j=>inPeriod(j.first_seen,asOf,days)).length;
  return {n,complete:start!==null&&asOf!==null&&start<=asOf-days*DAY,daysObserved:start===null||asOf===null?null:Math.max(0,Math.min(days,(asOf-start)/DAY))}
 }
 function aggregate(jobs,asOf){
  const groups=new Map(), seen=new Set();
  for(const j of jobs){
   if(!j.id||seen.has(j.id))continue;seen.add(j.id);
   const k=key(j.company);if(k==='unknown'||k==='unknown employer')continue;
   if(!groups.has(k))groups.set(k,{key:k,name:j.company,jobs:[],open:[],names:new Set()});
   const c=groups.get(k);c.names.add(j.company);c.jobs.push(j);if(j.active)c.open.push(j)
  }
  return [...groups.values()].map(c=>{
   c.name=({rbc:'RBC',bmo:'BMO',td:'TD',tcs:'Tata Consultancy Services',cibc:'CIBC',scotiabank:'Scotiabank',manulife:'Manulife','sun life':'Sun Life'})[c.key]||c.name;
   c.active=c.open.length;c.new1=c.jobs.filter(j=>inPeriod(j.first_seen,asOf,1)).length;c.new7=c.jobs.filter(j=>inPeriod(j.first_seen,asOf,7)).length;c.new30=c.jobs.filter(j=>inPeriod(j.first_seen,asOf,30)).length;
   c.latest=c.jobs.reduce((a,j)=>Math.max(a,timestamp(j.first_seen)||0),0);
   c.roles=countBy(c.open,j=>j.role);c.locations=countBy(c.open,j=>j.location);c.remote=c.open.filter(j=>j.remote).length;
   c.posted7=c.open.filter(j=>inPeriod(j.posted_at,asOf,7)).length;c.dated=c.open.filter(j=>timestamp(j.posted_at)!==null&&timestamp(j.posted_at)<=asOf).length;
   return c
  })
 }
 function bins(jobs,asOf,days,start=null){const step=days===7?1:days===30?5:1,count=Math.ceil(days/step),rows=uniqueJobs(jobs);return Array.from({length:count},(_,i)=>{const from=asOf-(count-i)*step*DAY,to=asOf-(count-i-1)*step*DAY;return {from,to,covered:start!==null&&start<=to,partial:start!==null&&start>from&&start<=to,n:rows.filter(j=>{const t=timestamp(j.first_seen);return t!==null&&t>from&&t<=to}).length}})}
 const api={key,aggregate,bins,inPeriod,uniqueJobs,regionJobs,historyInfo,periodStats};
 if(typeof module!=='undefined'&&module.exports){module.exports=api;return}
 const $=id=>document.getElementById(id);
 const el=(tag,t='',cls)=>{const e=document.createElement(tag);e.textContent=t;if(cls)e.className=cls;return e};
 const num=x=>x.toLocaleString('en-CA');
 const fmt=t=>new Date(t).toLocaleDateString('en-CA',{timeZone:'America/Toronto',month:'short',day:'numeric'});
 let watch=new Set();try{watch=new Set(JSON.parse(localStorage.getItem('radar:company-watchlist')||'[]').filter(x=>typeof x==='string'))}catch{}
 let latest=[],context={},selected='',limit=12,filter='',order='active',onlyWatch=false,trendDays=7;
 function save(){try{localStorage.setItem('radar:company-watchlist',JSON.stringify([...watch]));return true}catch{return false}}
 function button(label,fn,cls){const b=el('button',label,cls);b.type='button';b.onclick=fn;return b}
 function choose(k){selected=k;draw();$('ci-detail').scrollIntoView({behavior:'smooth',block:'nearest'})}
 function tile(label,value,note){const t=el('div','','ci-kpi');t.append(el('small',label),el('strong',String(value)));if(note)t.append(el('small',note,'overview-note'));return t}
 function periodTile(label,jobs,days){const p=periodStats(jobs,context.asOf,context.start,days);return tile(label,p.n===null?'—':num(p.n),p.complete?'Observed discoveries only':p.daysObserved===null?'History unavailable':'Partial history · '+(p.daysObserved<1?Math.round(p.daysObserved*24)+'h':p.daysObserved.toFixed(1)+' days')+' tracked')}
 function countBars(target,rows){target.replaceChildren();const max=Math.max(1,...rows.map(x=>x[1]));if(!rows.length){target.append(el('p','No collected active listings in this group.'));return}for(const [label,n] of rows){const r=el('div','','ci-bar-row'),top=el('div','','ci-bar-label'),track=el('div','','ci-track'),bar=el('div','','ci-fill');top.append(el('span',label),el('strong',num(n)));bar.style.width=(100*n/max)+'%';track.append(bar);r.append(top,track);target.append(r)}}
 function watchButton(c){const b=button(watch.has(c.key)?'★ Watching':'☆ Watch company',()=>{if(watch.has(c.key))watch.delete(c.key);else watch.add(c.key);const persisted=save();draw();$('ci-watch-note').textContent=persisted?'Watchlist saved in this browser. No email alerts.':'Watchlist available for this session only; browser storage is unavailable.'},'ci-watch');b.setAttribute('aria-pressed',String(watch.has(c.key)));return b}
 function drawDetail(c){
  const dest=$('ci-detail');dest.replaceChildren();
  if(!c){dest.append(el('p','Choose an employer to see its roles, locations and recent discovery activity.'));return}
  const heading=el('div','','ci-detail-heading');const h=el('div');h.append(el('small','EMPLOYER PROFILE'),el('h3',c.name));heading.append(h,watchButton(c));dest.append(heading);
  const tiles=el('div','','ci-stats');tiles.append(tile('Active collected listings',num(c.active),'Verify availability on original posting'),periodTile('First discovered · 24h',c.jobs,1),periodTile('First discovered · 7d',c.jobs,7),periodTile('First discovered · 30d',c.jobs,30));dest.append(tiles);
  const actions=el('div','','ci-actions');const view=button('Browse '+num(c.active)+' active jobs',()=>context.openCompany(c.key,c.name),'ci-primary');view.disabled=!c.active;actions.append(view);dest.append(actions);
  const known=el('div','','ci-stats');known.append(tile('Posted in last 7 days (known)',c.dated?num(c.posted7):'—',c.dated?'Based on recorded original posting dates':'No original posting dates available'),tile('Active listings without posting date',num(c.active-c.dated),'Not counted as newly posted'));dest.append(known,el('p','Discovery is when Career Radar first collected a listing. It is not the original posting date or a completed hire. Closed listings remain in historical discovery counts.','overview-note'));
  const cols=el('div','','ci-detail-grid');const a=el('div'),b=el('div');a.append(el('h4','Roles currently advertised'));b.append(el('h4','Locations'));const rb=el('div'),lb=el('div');a.append(rb);b.append(lb);countBars(rb,c.roles);countBars(lb,c.locations.slice(0,8));cols.append(a,b);dest.append(cols);
  const timeline=el('div','','ci-timeline');const title=el('div','','ci-detail-heading');title.append(el('h4','New listing discoveries'));const toggle=el('select');toggle.setAttribute('aria-label','Company discovery chart period');toggle.append(new Option('7 days','7'),new Option('30 days','30'));toggle.value=String(trendDays);toggle.onchange=()=>{trendDays=+toggle.value;drawDetail(c)};title.append(toggle);timeline.append(title);
  const graph=el('div','','ci-timeline-grid'),series=bins(c.jobs,context.asOf,trendDays,context.start),max=Math.max(1,...series.map(x=>x.n));graph.style.gridTemplateColumns='repeat('+series.length+', minmax(0,1fr))';
  for(const x of series){const col=el('div','','ci-time-col');const label=el('strong',x.covered?num(x.n)+(x.partial?'*':''):'—');const track=el('div','','ci-time-track');if(!x.covered)track.style.opacity='.35';const bar=el('div','','ci-time-fill');bar.style.height=(x.covered?100*x.n/max:0)+'%';track.append(bar);col.title=fmt(x.from)+' – '+fmt(x.to)+': '+(x.covered?x.n+' discoveries'+(x.partial?' (partial tracking window)':''):'No history collected');col.append(label,track,el('small',fmt(x.to)));graph.append(col)}
  timeline.append(graph,el('p','Discovery activity, not hires. — = before tracking began; * = partial interval. Even observed intervals may have incomplete source coverage.','overview-note'));dest.append(timeline);
  const openings=el('div','','ci-openings');openings.append(el('h4','Latest collected active openings'));
  for(const j of [...c.open].sort((a,b)=>(timestamp(b.first_seen)||0)-(timestamp(a.first_seen)||0)).slice(0,5)){const item=el('div','','ci-opening');const d=el('div');d.append(el('strong',j.title),el('small',j.location+' · '+(j.verification?'Check availability':'Monitored listing')));item.append(d);if(typeof j.url==='string'&&j.url.startsWith('https://')){const link=el('a','Apply / view');link.href=j.url;link.target='_blank';link.rel='noopener noreferrer';item.append(link)}openings.append(item)}
  if(!c.open.length)openings.append(el('p','No active listings collected for this employer.'));dest.append(openings)
 }
 function draw(){
  const root=$('company-intelligence');if(!root)return;
  const open=latest.filter(c=>c.active>0),fresh=latest.filter(c=>c.new7>0);
  const summary=$('ci-summary');summary.replaceChildren(tile('Companies with active jobs',num(open.length)),tile('Companies with discoveries · 7d',num(fresh.length),periodStats([],context.asOf,context.start,7).complete?'Observed activity':'Partial tracking window'),tile('Active remote listings',num(open.reduce((a,c)=>a+c.remote,0))),tile('Watched companies',num(watch.size)));
  $('ci-context').textContent=context.region+' · All 15 target roles · '+(context.asOf!==null?('Collection as of '+new Date(context.asOf).toLocaleString('en-CA',{timeZone:'America/Toronto'})+' ET · Tracking since '+(context.start===null?'unknown':new Date(context.start).toLocaleDateString('en-CA',{timeZone:'America/Toronto'}))+(context.stale?' · Refresh overdue':'')+' · Observed listings, not total market'):'Awaiting data');
  const q=filter.trim().toLowerCase();let rows=latest.filter(c=>(onlyWatch?watch.has(c.key):(c.active>0||c.new30>0))&&(!q||[c.name,c.key,...c.names].some(n=>String(n).toLowerCase().includes(q))));
  if(onlyWatch){for(const k of watch)if(!latest.some(c=>c.key===k)&&(!q||k.includes(q)))rows.push({key:k,name:k,active:0,new1:0,new7:0,new30:0,jobs:[],open:[],roles:[],locations:[],names:new Set([k]),remote:0,dated:0,posted7:0,latest:0})}
  rows.sort((a,b)=>order==='name'?a.name.localeCompare(b.name):(b[order]||0)-(a[order]||0)||b.active-a.active||a.name.localeCompare(b.name));
  const board=$('ci-rankings');board.replaceChildren();const top=rows.slice(0,limit);const scale=Math.max(1,...rows.map(c=>order==='name'?c.active:c[order]||0));
  const metric=({active:'active',new1:'new / 24h',new7:'new / 7d',new30:'new / 30d',name:'active'})[order];
  top.forEach((c,i)=>{const card=el('div','','ci-company');const title=el('div','','ci-company-title');const pick=button((i+1)+'. '+c.name,()=>choose(c.key),'ci-company-name');pick.setAttribute('aria-expanded',String(selected===c.key));title.append(pick,watchButton(c));const info=el('div','','ci-bar-label');const value=order==='name'?c.active:(c[order]||0);info.append(el('span',num(c.active)+' active · '+num(c.new7)+' new / 7d'),el('strong',num(value)+' '+metric));const track=el('div','','ci-track'),fill=el('div','','ci-fill');fill.style.width=(100*value/scale)+'%';track.append(fill);card.append(title,info,track,el('small',c.roles.slice(0,2).map(x=>x[0]).join(' · ')||'No active roles'));board.append(card)});
  if(!rows.length)board.append(el('p',onlyWatch?'No watched companies match this filter. Watch an employer to find it here.':'No employers match this search.'));
  const more=$('ci-more');more.hidden=rows.length<=limit;more.textContent='Show more companies ('+Math.min(limit,rows.length)+' / '+rows.length+')';
  const chosen=rows.find(c=>c.key===selected);if(!chosen)selected=rows[0]?.key||'';drawDetail(chosen||rows[0])
 }
 function init(){
  $('ci-search').oninput=e=>{filter=e.target.value;limit=12;draw()};
  $('ci-sort').onchange=e=>{order=e.target.value;limit=12;draw()};
  $('ci-watch-only').onchange=e=>{onlyWatch=e.target.checked;limit=12;draw()};
  $('ci-more').onclick=()=>{limit+=12;draw()}
 }
 let initialized=false;
 api.render=function(jobs,opts){if(!$('company-intelligence'))return;if(!initialized){init();initialized=true}context={...opts,asOf:timestamp(opts.asOf),start:timestamp(opts.start)};latest=aggregate(jobs,context.asOf);draw()};
 root.CompanyIntel=api
})(typeof window!=='undefined'?window:globalThis);
