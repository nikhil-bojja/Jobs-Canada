'use strict';
const assert=require('node:assert/strict');
const {key,aggregate,bins,inPeriod,regionJobs,historyInfo,periodStats}=require('../docs/company.js');
const now=Date.parse('2026-12-08T00:00:00Z');
const jobs=[
 {id:'a',company:'RBC',role:'Data Engineer',location:'Toronto',active:true,first_seen:'2026-12-07T12:00:00Z',posted_at:'2026-12-01T12:00:00Z'},
 {id:'b',company:'Royal Bank of Canada',role:'AI Engineer',location:'Remote Canada',active:true,remote:true,first_seen:'2026-12-05T00:00:00Z'},
 {id:'c',company:'RBC',role:'Data Engineer',location:'Toronto',active:false,first_seen:'2026-11-15T00:00:00Z'},
 {id:'d',company:'BMO Financial Group',role:'Data Analyst',location:'Toronto',active:true,first_seen:'2026-12-07T12:00:00Z'},
 {id:'e',company:'Unknown',role:'Data Analyst',active:true,first_seen:'2026-12-07T12:00:00Z'}
];
assert.equal(key(' BMO Financial Group '),'bmo');
assert.equal(key('ROYAL BANK OF CANADA'),'rbc');
assert.equal(key('Example & Company'),'example and company');
const data=aggregate([...jobs,jobs[0]],now);
assert.equal(data.length,2);
const rbc=data.find(c=>c.key==='rbc');
assert.equal(rbc.active,2);
assert.equal(rbc.new1,1);
assert.equal(rbc.new7,2);
assert.equal(rbc.new30,3);
assert.equal(rbc.remote,1);
assert.equal(rbc.dated,1);
assert.equal(rbc.posted7,1);
assert.equal(rbc.roles.reduce((n,x)=>n+x[1],0),2);
assert.equal(bins(rbc.jobs,now,7).reduce((n,x)=>n+x.n,0),rbc.new7);
assert.equal(bins(rbc.jobs,now,30).reduce((n,x)=>n+x.n,0),rbc.new30);
assert.equal(inPeriod('2026-12-09T00:00:00Z',now,7),false);
assert.equal(inPeriod(null,now,7),false);
console.log('Company intelligence regression tests passed.');

const start=Date.parse('2026-12-05T00:00:00Z');
const feed={updated_at:'2026-12-08T00:00:00Z',last_success:'2026-12-08T00:00:00Z',history_started_at:'2026-12-05T00:00:00Z',jobs:jobs.filter(j=>j.active).map(j=>({...j,ontario:j.location==='Toronto',gta:j.location==='Toronto'}))};
const h=historyInfo(feed,now+5*3600000);
assert.equal(h.asOf,now);assert.equal(h.start,start);assert.equal(h.stale,true);
assert.equal(historyInfo(feed,now+2*3600000).stale,false);
assert.equal(periodStats(rbc.jobs,now,start,7).complete,false);
assert.equal(periodStats(rbc.jobs,now,start,7).daysObserved,3);
assert.equal(periodStats(rbc.jobs,now,start,1).complete,true);
assert.equal(periodStats([...rbc.jobs,rbc.jobs[0]],now,start,1).n,1);
assert.equal(regionJobs(feed.jobs,'ontario').length,2);
assert.equal(regionJobs(feed.jobs,'remote').length,1);
assert.equal(regionJobs([{id:'us',location:'Ontario, CA',ontario:false}], 'ontario').length,0);
assert.equal(bins(rbc.jobs,now,7,start).filter(x=>!x.covered).length,3);
assert.equal(periodStats([],null,null,7).n,null);
console.log('History coverage, shared time, and geographic filter tests passed.');
