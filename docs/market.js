'use strict';
(async function(){
const root=document.getElementById('government-market');
function e(tag,t){const x=document.createElement(tag);x.textContent=t;return x}
function link(t,url){const a=e('a',t);a.href=url;a.target='_blank';a.rel='noopener';return a}
try{
const res=await fetch('data/market.json',{cache:'no-store'});if(!res.ok)throw Error(res.status);const d=await res.json();
const region=e('select','');for(const g of ['Ontario','Canada'])region.append(new Option(g,g));root.append(region);
const content=e('div','');root.append(content);
function draw(){
content.replaceChildren();content.append(e('p','Historical data status: '+d.history_status+' · Latest available quarters, not completed hires.'));
const data=d.history[region.value]||{};
const table=e('table','');const h=e('tr','');for(const s of ['Occupational group','Quarter','Vacancies','Offered hourly wage','Year-over-year change'])h.append(e('th',s));table.append(h);
for(const [code,group] of Object.entries(data)){
const qs=Object.keys(group).sort();
for(const [i,q] of qs.entries()){
const a=group[q],prev=group[qs[i-4]],change=prev?.vacancies>0&&a.vacancies!=null?((a.vacancies/prev.vacancies-1)*100).toFixed(1)+'%':'—';
const tr=e('tr','');for(const s of [d.codes[code]+' ('+code+')',q,a.vacancies?.toLocaleString()??'—',a.wage!=null?'$'+a.wage.toFixed(2):'—',change])tr.append(e('td',s));table.append(tr)
}}
if(Object.keys(data).length)content.append(table);else content.append(e('p','No occupational records available for this geography yet.'));
content.append(e('h3','2027 career outlook — Ontario'),e('p','Official Job Bank 2025–2027 outlook by approximate occupational group. This is a qualitative outlook, not a numerical prediction or a hiring probability. Groups repeat across roles and must not be summed.'));
const rank={'Moderate':2,'Limited':1,'Very limited':0};
const items=Object.entries(d.role_map).sort((a,b)=>(rank[d.outlook[b[1]]]??-1)-(rank[d.outlook[a[1]]]??-1));
for(const [role,code] of items)content.append(e('p',role+' — '+(d.outlook[code]||'Not assessed here')+' · Proxy: '+d.codes[code]));
content.append(link('Statistics Canada vacancy data',d.source_page),e('p',''),link('Job Bank Ontario outlook',d.outlook_source),e('p',''),link('National long-term COPS projections (2026–2035)',d.cops_source));
}
region.onchange=draw;draw();
}catch(err){root.append(e('p','Government data not available yet: '+err.message))}
})();
