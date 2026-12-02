/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const code=readFileSync(new URL('../../../src/OpenSource1.Blazor/wwwroot/app.notificaciones.js',import.meta.url),'utf8');
for(const [denial,message] of [[401,'La sesión ha vencido'],[403,'Acceso a notificaciones denegado']]) {
 test(`Empty count still announces 503 to ${denial} once and stops without changing focus`,async()=>{
  const count={textContent:'2'},status={textContent:''},focus={},events=[];let liveText='', timer;
  const live={get textContent(){return liveText;},set textContent(value){liveText=value;events.push(value);}};
  const root={dataset:{state:'ready'},querySelector(s){return s.includes('-count')?count:s.includes('-live')?live:status;}};
  const document={readyState:'complete',visibilityState:'visible',activeElement:focus,addEventListener(){},querySelectorAll:s=>s==='[data-ax-notificaciones]'?[root]:[]};
  const responses=[503,503,denial];const sandbox={document,AbortController,fetch:async()=>({status:responses.shift(),ok:false}),addEventListener(){},setTimeout(fn,ms){assert.equal(ms,15000);timer=fn;return 1;},clearTimeout(){timer=null;}};
  sandbox.window=sandbox;vm.runInNewContext(code,sandbox);
  async function tick(){const fn=timer;timer=null;await fn();}
  await tick();assert.equal(count.textContent,'');assert.deepEqual(events,['Resumen no disponible']);
  await tick();assert.deepEqual(events,['Resumen no disponible']);
  await tick();assert.equal(count.textContent,'');assert.equal(liveText,message);assert.equal(status.textContent,message);
  assert.deepEqual(events,['Resumen no disponible',message]);assert.equal(timer,null);assert.equal(document.activeElement,focus);
 });
}
