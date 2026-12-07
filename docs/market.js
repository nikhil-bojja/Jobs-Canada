'use strict';
(async function(){
const root=document.getElementById('government-market');
function e(tag,t,cls){const x=document.createElement(tag);x.textContent=t;if(cls)x.className=cls;return x}
function link(t,url){const a=e('a',t);a.href=url;a.target='_blank';a.rel='noopener';return a}
function svg(tag,attrs){const x=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);return x}
try{
const res=await fetch('data/market.json',{cache:'no-store'});if(!res.ok)throw Error(res.status);const d=await res.json();
const groups=['Moderate','Limited','Very limited','Not assessed'];const colors=['#42d6ad','#f3c36a','#fa8792','#91a4bd'];
root.append(e('h3','2027 career outlook · Ontario'));
root.append(e('p','Official 2025–2027 occupational outlook, mapped approximately to your 15 roles. Categories are not probabilities.'));
const items=Object.entries(d.role_map);
const summary=e('div','','outlook-summary');
groups.forEach((g,i)=>{const roles=items.filter(([r,c])=>(d.outlook[c]||'Not assessed')===g);const card=e('div','','outlook-card');card.style.setProperty('--accent',colors[i]);card.append(e('strong',String(roles.length)),e('span',g),e('small','target roles'));summary.append(card)});
root.append(summary);
const legend=e('div','','outlook-legend');groups.forEach((g,i)=>{const s=e('span',g);s.style.color=colors[i];legend.append(s)});root.append(legend);
const chart=e('div','','outlook-chart');
groups.forEach((g,i)=>{for(const [role,code] of items.filter(([r,c])=>(d.outlook[c]||'Not assessed')===g)){const row=e('div','','outlook-row');const name=e('span',role);name.title='Proxy: '+d.codes[code];const track=e('div','','outlook-track');if(i<3){const bar=e('div','','outlook-bar');bar.style.width=[100,66,33][i]+'%';bar.style.background=colors[i];track.append(bar)}else track.append(e('small','No assessment'));const label=e('span',g);label.style.color=colors[i];row.append(name,track,label);chart.append(row)}});root.append(chart);
const detail=e('details','');detail.append(e('summary','View occupational mappings and methodology'));for(const [role,code] of items)detail.append(e('p',role+' → '+d.codes[code]+' ('+code+')'));detail.append(e('p','Bar lengths encode ordinal categories only. Multiple roles share a proxy; counts cannot be added.'));root.append(detail);
root.append(e('h3','Historical vacancy trend'));
const region=e('select','');for(const g of ['Ontario','Canada'])region.append(new Option(g,g));const occupation=e('select','');const controls=e('div','','filters');controls.append(region,occupation);root.append(controls);const content=e('div','');root.append(content);
function draw(){content.replaceChildren();const group=d.history?.[region.value]?.[occupation.value]||{};const rows=Object.entries(group).sort().filter(([q,v])=>Number.isFinite(v.vacancies));if(!rows.length){content.append(e('p','Historical vacancy data unavailable for this selection. '+d.history_status));return}
const last=rows.at(-1), first=rows[0], stats=e('div','','outlook-summary');for(const [label,val] of [['Latest vacancies',last[1].vacancies.toLocaleString()],['Latest quarter',last[0]],['Offered hourly wage',last[1].wage==null?'—':'$'+last[1].wage.toFixed(2)],['Change across shown quarters',first[1].vacancies>0?((last[1].vacancies/first[1].vacancies-1)*100).toFixed(1)+'%':'—']]){const box=e('div','','outlook-card');box.append(e('strong',val),e('small',label));stats.append(box)}content.append(stats);
const v=svg('svg',{viewBox:'0 0 620 260',width:'100%',role:'img','aria-label':'Quarterly vacancy counts'}), max=Math.max(1,...rows.map(x=>x[1].vacancies)), w=500/rows.length;
for(let i=0;i<=4;i++){const y=220-i*45;v.append(svg('line',{x1:65,x2:600,y1:y,y2:y,stroke:'#31465e'}));const t=svg('text',{x:55,y:y+4,'text-anchor':'end',fill:'#a8b7ca','font-size':11});t.textContent=Math.round(max*i/4).toLocaleString();v.append(t)}
rows.forEach(([q,x],i)=>{const height=x.vacancies/max*180,px=75+i*w;const b=svg('rect',{x:px,y:220-height,width:Math.max(10,w-22),height,rx:5,fill:'#42d6ad'});const title=svg('title',{});title.textContent=q+': '+x.vacancies.toLocaleString();b.append(title);v.append(b);const t=svg('text',{x:px+(w-22)/2,y:240,'text-anchor':'middle',fill:'#c8d6e8','font-size':12});t.textContent=q;v.append(t)});content.append(v,e('small','Statistics Canada · quarterly vacancies, not actual hires.'));
}
function options(){occupation.replaceChildren();for(const c of Object.keys(d.history?.[region.value]||{}))occupation.append(new Option(d.codes[c]||c,c));draw()}region.onchange=options;occupation.onchange=draw;options();
const sources=e('div','','source-links');sources.append(link('Statistics Canada',d.source_page),link('Job Bank outlook',d.outlook_source),link('COPS projections',d.cops_source));root.append(sources);
}catch(err){root.append(e('p','Government data not available yet: '+err.message))}
})();