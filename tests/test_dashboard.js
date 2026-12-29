'use strict';
// Exercise the production UI scripts against the current real feed with a small DOM harness.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const feed=JSON.parse(fs.readFileSync('docs/data/jobs.json','utf8'));
class Node {
 constructor(tag='div'){this.tag=tag;this.textContent='';this.children=[];this.style={};this.attrs={};this.value='';this.hidden=false;this.checked=false;this.disabled=false;this.events={};this.classes=new Set();this.classList={toggle:(name,on)=>on?this.classes.add(name):this.classes.delete(name)}}
 append(...n){this.children.push(...n)}
 replaceChildren(...n){this.children=n}
 setAttribute(k,v){this.attrs[k]=String(v)}
 addEventListener(k,v){this.events[k]=v}
 scrollIntoView(){}
 get selectedOptions(){return this.children.filter(x=>x.value===this.value)}
}
class Option extends Node{constructor(t,v){super('option');this.textContent=t;this.value=v===undefined?t:v}}
const html=fs.readFileSync('docs/index.html','utf8');
const ids=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m=>[m[1],new Node()]));
for(const [id,options,def] of [['region',[['All Ontario','ontario'],['Toronto / GTA','gta'],['All Canada','all'],['Remote Canada','remote']],'ontario'],['period',[['7 days','7']],'7'],['role',[['All roles','']],''],['source-filter',[['All job sources','']],''],['tracking',[['All active jobs','']],''],['ci-sort',[['Most active openings','active']],'active']]){ids[id].append(...options.map(x=>new Option(...x)));ids[id].value=def}
const document={getElementById:id=>ids[id]||null,createElement:tag=>new Node(tag)};
const store=new Map(),window={},localStorage={getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)};
let response=feed,networkError=false;
const sandbox={document,window,localStorage,Option,console,fetch:async()=>{if(networkError)throw Error('offline');return {ok:true,json:async()=>response}},setInterval:()=>0,setTimeout:()=>0,URL,Blob};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync('docs/company.js','utf8'),sandbox);vm.runInContext(fs.readFileSync('docs/app.js','utf8'),sandbox);
const walk=(node,p)=>{if(p(node))return node;for(const x of node.children){const found=walk(x,p);if(found)return found}};
const allText=n=>[String(n.textContent),...n.children.map(allText)].join(' ');
const tick=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 await tick();
 const api=window.CompanyIntel,h=api.historyInfo(feed),all=api.regionJobs(feed.jobs,'all').filter(j=>j.active),ont=api.regionJobs(feed.jobs,'ontario').filter(j=>j.active);
 assert.equal(ids['canada-total'].textContent,all.length.toLocaleString('en-CA'));
 assert.equal(ids['ontario-total'].textContent,ont.length.toLocaleString('en-CA'));
 assert.equal(ids['quality-metrics'].children.length,5);
 assert.equal(ids['province-overview'].children.length,14);
 assert.equal(ids['agent-kpis'].children.length,5);
 assert.equal(ids['source-kpis'].children.length,6);
 assert.ok(ids['source-summary'].textContent);
 if(feed.source_intelligence)assert.equal(ids['source-kpis'].children[0].children[0].textContent,feed.source_intelligence.configured);
 assert.equal(ids['quick-actions'].children.length,5);
 assert.match(ids['quality-health'].textContent,/Latest source attempts/);
 assert.equal(Number(ids.metrics.children[0].children[0].textContent),ont.length);
 for(const [i,days] of [1,7,30].entries()){
  const p=api.periodStats(api.regionJobs(feed.jobs,'ontario'),h.asOf,h.start,days);
  assert.equal(Number(ids.metrics.children[i+1].children[0].textContent),p.n);
  assert.match(allText(ids.metrics.children[i+1]),p.complete?/Observed discoveries/:/Partial history/);
 }
 const companies=api.aggregate(api.regionJobs(feed.jobs,'ontario'),h.asOf).filter(c=>c.active).sort((a,b)=>b.active-a.active||a.name.localeCompare(b.name));
 if(companies.length){
  const c=companies[0],details=ids['ci-detail'];
  assert.ok(allText(details).includes(c.name));
  const browse=walk(details,n=>String(n.textContent).startsWith('Browse ')&&n.tag==='button');
  assert.ok(browse);browse.onclick();
  assert.equal(ids.result.textContent,c.active+' matching jobs');
  assert.equal(ids.jobs.children.length,Math.min(c.active,36));
  const watch=walk(details,n=>n.textContent==='☆ Watch company');watch.onclick();
  assert.ok(JSON.parse(store.get('radar:company-watchlist')).includes(c.key));
  ids['clear-company-filter'].events.click();
  assert.equal(ids.result.textContent,ont.length+' matching jobs');
 }
 ids.region.value='all';ids.region.oninput();
 assert.equal(Number(ids.metrics.children[0].children[0].textContent),all.length);
 assert.equal(ids.result.textContent,all.length+' matching jobs');
 assert.equal(ids.jobs.children.length,Math.min(all.length,36));
 if(all.length>36){ids['next-page'].onclick();assert.match(ids['page-label'].textContent,/Page 2/);ids['prev-page'].onclick();assert.match(ids['page-label'].textContent,/Page 1/)}
 ids['quick-actions'].children[1].onclick();assert.equal(ids.result.textContent,all.filter(j=>j.freshness==='observed_in_feed').length+' matching jobs');ids['reset-filters'].onclick();
 ids['freshness-filter'].value='observed_in_feed';ids['freshness-filter'].oninput();
 assert.equal(ids.result.textContent,all.filter(j=>j.freshness==='observed_in_feed').length+' matching jobs');
 ids['freshness-filter'].value='';ids['freshness-filter'].oninput();
 // Expired discoveries remain searchable and trackable, but not active.
 const aged={...all[0],id:'fixture-expired-discovery',title:'Fixture expired discovery',company:'Fixture company',url:'https://example.com/job/fixture',active:false,freshness:'needs_verification',verification:'Discovery evidence expired',source_links:{},source_urls:[]};
 response={...feed,jobs:[...feed.jobs,aged]};await ids['refresh-jobs'].onclick();
 assert.equal(ids['canada-total'].textContent,all.length.toLocaleString('en-CA'));
 assert.equal(ids.result.textContent,all.length+' matching jobs');
 ids.query.value='Fixture expired discovery';ids.query.oninput();
 assert.equal(ids.result.textContent,'1 matching jobs');
 assert.match(allText(ids.jobs),/Needs verification/);
 assert.match(allText(ids.jobs),/Discovery expired/);
 const tracking=walk(ids.jobs,n=>n.tag==='select');tracking.value='Applied';tracking.onchange();
 assert.equal(store.get('radar:'+aged.id),'Applied');
 ids.query.value='';ids.query.oninput();ids['freshness-filter'].value='needs_verification';ids['freshness-filter'].oninput();
 assert.equal(ids.result.textContent,api.regionJobs(response.jobs,'all').filter(j=>j.freshness==='needs_verification'&&!j.active).length+' matching jobs');
 ids['freshness-filter'].value='';ids['freshness-filter'].oninput();ids.tracking.value='Applied';ids.tracking.oninput();
 assert.equal(ids.result.textContent,'1 matching jobs');
 assert.equal(walk(ids.jobs,n=>n.tag==='select').value,'Applied');
 ids['reset-filters'].onclick();
 assert.equal(ids.result.textContent,all.length+' matching jobs');
 response=feed;await ids['refresh-jobs'].onclick();
 response={...feed,jobs:[...feed.jobs,{id:'bad'}]};await ids['refresh-jobs'].onclick();
 assert.match(ids.status.textContent,/Invalid job feed.*Showing last valid collection/);
 assert.equal(ids['canada-total'].textContent,all.length.toLocaleString('en-CA'));
 response={...feed,updated_at:'2000-01-01T00:00:00Z'};await ids['refresh-jobs'].onclick();
 assert.match(ids.status.textContent,/Older snapshot received/);
 response=feed;networkError=true;await ids['refresh-jobs'].onclick();
 assert.match(ids.status.textContent,/Showing last valid collection/);
 assert.equal(ids['canada-total'].textContent,all.length.toLocaleString('en-CA'));
 console.log('Dashboard integration passed: live-feed totals, company drilldown, watchlist, region switching, partial history, and offline recovery.');
})().catch(e=>{console.error(e);process.exitCode=1});
