/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import vm from 'node:vm';
import {createServer} from 'node:http';
const source=new URL('../../../src/OpenSource1.Blazor/wwwroot/app.notificaciones.js',import.meta.url);
function deferred(){let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};}
function harness(fetchImpl){
  let now=0,next=0; const timers=new Map(),listeners=new Map(),blazor=new Map(),requests=[];
  const el=(text='')=>({textContent:text,hidden:false,dataset:{},writes:0,setAttribute(k,v){this[k]=v;}});
  const count=el('7'),live=el(),status=el(),action=el(),protectedData=el(),link=el();
  let roots=[{dataset:{},querySelector(s){return ({'[data-ax-notificaciones-count]':count,'[data-ax-notificaciones-live]':live,'[data-ax-notificaciones-status]':status})[s];}}];
  let text='';Object.defineProperty(live,'textContent',{get:()=>text,set:v=>{text=v;live.writes++;}});
  const on=(map,k,fn)=>{if(!map.has(k))map.set(k,new Set());map.get(k).add(fn);};
  const doc={visibilityState:'visible',readyState:'complete',activeElement:action,querySelectorAll(s){if(s==='[data-ax-notificaciones]')return roots;if(s.includes('protected'))return [protectedData];if(s.includes('action'))return [action];if(s.includes('link')||s.includes('href'))return [link];return [];},addEventListener:(k,f)=>on(listeners,k,f)};
  const context={document:doc,AbortController,console,window:null,Blazor:{addEventListener:(k,f)=>on(blazor,k,f)},addEventListener:(k,f)=>on(listeners,k,f),setTimeout:(fn,delay)=>{const id=++next;timers.set(id,{at:now+delay,fn});return id;},clearTimeout:id=>timers.delete(id),fetch:(url,opts)=>{const d=deferred();requests.push({url,opts,...d});return fetchImpl ? fetchImpl(url,opts) : d.promise;}};
  context.window=context;vm.runInNewContext(existsSync(source)?readFileSync(source,'utf8'):'',context);
  const flush=async()=>{for(let i=0;i<12;i++)await Promise.resolve();};
  const tick=async ms=>{const end=now+ms;for(;;){const entry=[...timers].sort((a,b)=>a[1].at-b[1].at)[0];if(!entry||entry[1].at>end)break;now=entry[1].at;timers.delete(entry[0]);entry[1].fn();await flush();}now=end;await flush();};
  const fire=async(k,isBlazor=false)=>{for(const f of (isBlazor?blazor:listeners).get(k)||[])f();await flush();};
  const respond=async(i,code,data)=>{requests[i].resolve({status:code,ok:code===200,json:async()=>data});await flush();};
  return {doc,count,live,status,action,protectedData,link,requests,timers,listeners,blazor,tick,fire,respond,flush,removeRoots:()=>{roots=[];},restoreRoots:()=>{roots=[{dataset:{},querySelector:s=>s.includes('-count')?count:s.includes('-live')?live:status}];}};
}
test('VisiblePollingSingleFlightAndCleanup_14999_15000_and_slow_body',async()=>{
 const h=harness();await h.tick(14999);assert.equal(h.requests.length,0);await h.tick(1);assert.equal(h.requests.length,1);
 const body=deferred();h.requests[0].resolve({status:200,ok:true,json:()=>body.promise});await h.flush();await h.tick(45000);assert.equal(h.requests.length,1);
 body.resolve({noLeidas:8});await h.flush();assert.equal(h.count.textContent,'8');assert.equal(h.doc.activeElement,h.action);
 await h.tick(14999);assert.equal(h.requests.length,1);await h.tick(1);assert.equal(h.requests.length,2);
 h.doc.visibilityState='hidden';await h.fire('visibilitychange');assert.equal(h.requests[1].opts.signal.aborted,true);assert.equal(h.timers.size,0);
 await h.respond(1,200,{noLeidas:99});assert.equal(h.count.textContent,'8');
});
test('EnhancedNavigation_three_reentries_one_timer_and_pagehide_aborts',async()=>{
 const h=harness();await h.tick(15000);assert.equal(h.requests.length,1);
 await h.fire('enhancednavigationstart',true);assert.equal(h.requests[0].opts.signal.aborted,true);assert.equal(h.timers.size,0);
 for(let i=0;i<3;i++){h.removeRoots();await h.fire('enhancedload',true);assert.equal(h.timers.size,0);h.restoreRoots();await h.fire('enhancedload',true);assert.equal(h.timers.size,1);}
 assert.equal(h.listeners.get('visibilitychange')?.size,1);assert.equal(h.blazor.get('enhancedload')?.size,1);
 await h.tick(15000);assert.equal(h.requests.length,2);await h.fire('pagehide');assert.equal(h.requests[1].opts.signal.aborted,true);assert.equal(h.timers.size,0);
});
for(const status of [401,403])test(`Authorization_${status}_withdraws_count_actions_and_stops`,async()=>{
 const h=harness();await h.tick(15000);assert.equal(h.requests.length,1);await h.respond(0,status,{noLeidas:999});assert.equal(h.count.textContent,'');assert.equal(h.action.hidden,true);assert.equal(h.protectedData.hidden,true);assert.equal(h.link.hidden,true);
 await h.tick(120000);assert.equal(h.requests.length,1);h.doc.visibilityState='hidden';await h.fire('visibilitychange');h.doc.visibilityState='visible';await h.fire('visibilitychange');await h.tick(15000);assert.equal(h.requests.length,1);
});
test('Unavailable503_withdraws_without_zero_and_retry_is_bounded',async()=>{
 const h=harness();await h.tick(15000);assert.equal(h.requests.length,1);
 for(let i=0;i<3;i++){await h.respond(i,503,{noLeidas:999});assert.equal(h.count.textContent,'');assert.match(h.status.textContent,/disponible/);assert.equal(h.protectedData.hidden,true);assert.equal(h.action.hidden,true);await h.tick(15000);}
 assert.equal(h.requests.length,3);assert.equal(h.timers.size,0);
});
test('AriaLive_only_on_change_and_hidden_documents_do_not_fetch',async()=>{
 const h=harness();h.doc.visibilityState='hidden';await h.fire('visibilitychange');await h.tick(15000);assert.equal(h.requests.length,0);
 h.doc.visibilityState='visible';await h.fire('visibilitychange');await h.tick(15000);assert.equal(h.requests.length,1);await h.respond(0,200,{noLeidas:7});assert.equal(h.live.writes,0);
 await h.tick(15000);await h.respond(1,200,{noLeidas:8});assert.equal(h.live.writes,1);assert.match(h.live.textContent,/8/);
 await h.tick(15000);await h.respond(2,200,{noLeidas:8});assert.equal(h.live.writes,1);assert.equal(h.doc.activeElement,h.action);
});
test('FreshSsrEntryAfterBoundedFailureCanResume',async()=>{
 const h=harness();await h.tick(15000);for(let i=0;i<3;i++){await h.respond(i,503,{});await h.tick(15000);}assert.equal(h.timers.size,0);
 h.restoreRoots();await h.fire('enhancedload',true);assert.equal(h.timers.size,1);await h.tick(15000);assert.equal(h.requests.length,4);
});
for(const mode of ['hidden','navigation','status503']) test(`NativeFetchUnfinishedBody_${mode}_closes_peer_before_teardown`,{timeout:6000},async()=>{
 const headers=deferred(),closed=deferred();let complete=false,peerClosed=false;
 const server=createServer((req,res)=>{res.writeHead(mode==='status503'?503:200,{'Content-Type':'application/json'});res.write('{"noLeidas":');res.on('close',()=>{complete=res.writableFinished;peerClosed=true;closed.resolve();});});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;
 try {
  const h=harness(async(_,opts)=>{const r=await fetch(`http://127.0.0.1:${port}/notificaciones/resumen`,opts);headers.resolve();return r;});
  await h.tick(15000);assert.equal(h.requests.length,1);await headers.promise;await h.flush();
  if(mode==='hidden'){h.doc.visibilityState='hidden';await h.fire('visibilitychange');}
  if(mode==='navigation')await h.fire('enhancednavigationstart',true);
  await closed.promise;assert.equal(peerClosed,true);assert.equal(complete,false);assert.equal(h.requests[0].opts.signal.aborted,true);
  assert.equal(h.count.textContent,mode==='status503'?'':'7');
  await h.fire('pagehide');assert.equal(h.timers.size,0);
  console.log(JSON.stringify({case:`NativeFetchUnfinishedBody_${mode}`,owner:'t_86348e15',run:135,host:'127.0.0.1',port,peerClosedBeforeTeardown:peerClosed,completedBody:false}));
 } finally {server.closeAllConnections();await new Promise(r=>server.close(r));assert.equal(server.listening,false);}
});
