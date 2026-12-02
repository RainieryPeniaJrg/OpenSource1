/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
const receipt=()=>JSON.parse(fs.readFileSync(process.env.AXION_LAB_RECEIPT,'utf8'));

// Client lifecycle scenario on the actual guarded ERP build. Controlled fetch/body promises are
// explicitly not proof of an API outage or transport cancellation; the real no-JS case below
// uses the real API. Native unfinished-body cancellation is also exercised in the stdlib unit file.
async function controlledSummary(page) {
 await page.addInitScript(()=>{
  const native=window.fetch.bind(window);
  window.__t2Summary={calls:[],pending:[],mode:200};
  // Keep polling suspended while the real SSR page loads and the test clock is paused.
  Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});
  window.fetch=(input,options={})=>{
   if(new URL(String(input),location.href).pathname!=='/notificaciones/resumen') return native(input,options);
   const state=window.__t2Summary;
   const call={signal:options.signal,bodyPending:false,bodyCompleted:false};state.calls.push(call);
   if(state.mode===401||state.mode===403||state.mode===503) return Promise.resolve(new Response('{}',{status:state.mode}));
   return Promise.resolve({ok:true,status:200,json:()=>{call.bodyPending=true;return new Promise(resolve=>{
    call.resolve=value=>{call.bodyCompleted=true;resolve(value);};state.pending.push(call.resolve);
   });}});
  };
 });
}
async function readyPolling(page) {
 await controlledSummary(page);
 await page.clock.install({time:new Date('2026-01-01T00:00:00Z')});
 await page.goto('/notificaciones');await expect(page.locator('[data-ax-notificacion]').first()).toBeVisible();
 await page.clock.pauseAt(new Date('2026-01-01T00:02:00Z'));
 await page.evaluate(()=>{Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});document.dispatchEvent(new Event('visibilitychange'));});
}
test('VisiblePollingSingleFlightAndCleanup',async({page})=>{
 await readyPolling(page);
 const focus=page.getByRole('button',{name:'Filtrar',exact:true});await focus.focus();
 const changedCount=await page.evaluate(()=>{
  const live=document.querySelector('[data-ax-notificaciones-live]');
  const initial=Number(document.querySelector('[data-ax-notificaciones-count]').textContent);
  if(!Number.isSafeInteger(initial)||initial<0)throw Error('Settled authorized SSR count required');
  __t2Summary.mutations=[];
  __t2Summary.observer=new MutationObserver(records=>{for(const _ of records)__t2Summary.mutations.push(live.textContent);});
  __t2Summary.observer.observe(live,{subtree:true,childList:true,characterData:true});
  __t2Summary.navigationStarts=0;__t2Summary.enhancedLoads=0;
  Blazor.addEventListener('enhancednavigationstart',()=>__t2Summary.navigationStarts++);
  Blazor.addEventListener('enhancedload',()=>__t2Summary.enhancedLoads++);
  return initial===8?9:8;
 });
 const live=page.locator('[data-ax-notificaciones-live]');await expect(live).toHaveAttribute('aria-live','polite');
 await page.clock.runFor(14999); expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(0);
 await page.clock.runFor(1); await expect.poll(()=>page.evaluate(()=>__t2Summary.calls.length)).toBe(1);
 await expect.poll(()=>page.evaluate(()=>__t2Summary.calls[0].bodyPending)).toBe(true);
 await page.clock.runFor(45000);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(1);
 await page.evaluate(count=>__t2Summary.calls[0].resolve({noLeidas:count}),changedCount);
 await expect(page.locator('[data-ax-notificaciones-count]')).toHaveText(String(changedCount));
 await expect(live).toHaveText(`${changedCount} notificaciones no leídas`);
 await expect.poll(()=>page.evaluate(()=>__t2Summary.mutations)).toEqual([`${changedCount} notificaciones no leídas`]);
 await expect(focus).toBeFocused();
 // Repeating the same ready state/count must not write the aria-live subtree again.
 await page.clock.runFor(15000);await expect.poll(()=>page.evaluate(()=>__t2Summary.calls[1]?.bodyPending)).toBe(true);
 await page.evaluate(async count=>{__t2Summary.calls[1].resolve({noLeidas:count});await Promise.resolve();await Promise.resolve();},changedCount);
 await expect(page.locator('[data-ax-notificaciones-count]')).toHaveText(String(changedCount));
 expect(await page.evaluate(()=>__t2Summary.mutations)).toEqual([`${changedCount} notificaciones no leídas`]);await expect(focus).toBeFocused();
 await page.clock.runFor(15000);await expect.poll(()=>page.evaluate(()=>__t2Summary.calls[2]?.bodyPending)).toBe(true);
 await page.evaluate(()=>{Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});document.dispatchEvent(new Event('visibilitychange'));});
 expect(await page.evaluate(()=>__t2Summary.calls[2].signal.aborted)).toBe(true);
 await page.clock.runFor(30000);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(3);
 await page.evaluate(async count=>{__t2Summary.calls[2].resolve({noLeidas:count+1});await Promise.resolve();await Promise.resolve();},changedCount);
 await expect(page.locator('[data-ax-notificaciones-count]')).toHaveText(String(changedCount));
 expect(await page.evaluate(()=>__t2Summary.mutations)).toEqual([`${changedCount} notificaciones no leídas`]);
 await page.evaluate(()=>{__t2Summary.observer.disconnect();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});document.dispatchEvent(new Event('visibilitychange'));});
 for(let i=0;i<3;i++){
  const before=await page.evaluate(()=>__t2Summary.calls.length);
  await page.clock.runFor(14999);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(before);
  await page.clock.runFor(1);await expect.poll(()=>page.evaluate(index=>__t2Summary.calls[index]?.bodyPending,before)).toBe(true);
  await page.clock.runFor(30000);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(before+1);
  const starts=await page.evaluate(()=>__t2Summary.navigationStarts),loads=await page.evaluate(()=>__t2Summary.enhancedLoads);
  // Actual enhanced navigation begins with a body pending, not only an idle timer.
  await page.getByRole('link',{name:'Perfil',exact:true}).click();await expect(page).toHaveURL(/account\/profile/);
  await expect(page.getByRole('heading',{name:'Mi perfil',exact:true})).toBeVisible();
  await expect.poll(()=>page.evaluate(()=>__t2Summary.navigationStarts)).toBeGreaterThan(starts);
  await expect.poll(()=>page.evaluate(()=>__t2Summary.enhancedLoads)).toBeGreaterThan(loads);
  expect(await page.evaluate(index=>__t2Summary.calls[index].signal.aborted,before)).toBe(true);
  const replacement=await page.locator('[data-ax-notificaciones]').evaluate(root=>({count:root.querySelector('[data-ax-notificaciones-count]').textContent,live:root.querySelector('[data-ax-notificaciones-live]').textContent,state:root.dataset.state}));
  // Resolve the old body AFTER the new view is installed; it must not render into it.
  await page.evaluate(async({index,count})=>{__t2Summary.calls[index].resolve({noLeidas:count});await Promise.resolve();await Promise.resolve();await Promise.resolve();},{index:before,count:Number(replacement.count)+1});
  expect(await page.evaluate(index=>__t2Summary.calls[index].bodyCompleted,before)).toBe(true);
  expect(await page.locator('[data-ax-notificaciones]').evaluate(root=>({count:root.querySelector('[data-ax-notificaciones-count]').textContent,live:root.querySelector('[data-ax-notificaciones-live]').textContent,state:root.dataset.state}))).toEqual(replacement);
  await page.getByRole('link',{name:'Abrir notificaciones',exact:true}).click();await expect(page.locator('#notificaciones-title')).toBeVisible();
  await expect(page.locator('[data-ax-notificacion]').first()).toBeVisible();
 }
 const before=await page.evaluate(()=>__t2Summary.calls.length);await page.clock.runFor(15000);await expect.poll(()=>page.evaluate(()=>__t2Summary.calls.length)).toBe(before+1);
 await expect.poll(()=>page.evaluate(index=>__t2Summary.calls[index].bodyPending,before)).toBe(true);
 await page.clock.runFor(45000);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(before+1);
 await page.evaluate(count=>{for(const resolve of __t2Summary.pending.splice(0))resolve({noLeidas:count});},changedCount);
 await expect(page.locator('[data-ax-notificaciones-count]')).toHaveText(String(changedCount));
 await page.emulateMedia({reducedMotion:'reduce'});
 await expect(page.locator('[data-ax-notificaciones]')).toHaveCSS('animation-name','none');
 await page.screenshot({path:test.info().outputPath('T2-B01-polling-ready.png'),fullPage:true});
});
for(const code of [401,403])test(`VisiblePollingSingleFlightAndCleanup_Authorization${code}`,async({page})=>{
 await readyPolling(page);
 await page.evaluate(code=>{__t2Summary.mode=code;},code);await page.clock.runFor(15000);
 await expect(page.locator('[data-ax-notificaciones-count]')).toHaveText('');await expect(page.locator('[data-ax-notificaciones-protected]')).toBeHidden();
 const before=await page.evaluate(()=>__t2Summary.calls.length);await page.clock.runFor(120000);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(before);
});
test('VisiblePollingSingleFlightAndCleanup_Unavailable503',async({page})=>{
 await readyPolling(page);
 await page.evaluate(()=>{__t2Summary.mode=503;});await page.clock.runFor(15000);await expect(page.locator('[data-ax-notificaciones-count]')).toHaveText('');
 await expect(page.locator('[data-ax-notificaciones-status]')).toHaveText('Resumen no disponible');
 await page.clock.runFor(120000);expect(await page.evaluate(()=>__t2Summary.calls.length)).toBe(3);
});
test('NoJsReadFormsWork',async({browser})=>{
 const lab=receipt();const context=await browser.newContext({javaScriptEnabled:false,baseURL:lab.urls.erp,storageState:lab.browser.storageState,ignoreHTTPSErrors:false});
 try {
  const page=await context.newPage();await page.goto('/notificaciones?soloNoLeidas=true');
  const row=page.locator(`[data-ax-notificacion="${lab.cases.unreadEventId}"]`);await expect(row).toBeVisible();
  await expect(row.getByRole('link')).toHaveAttribute('href','/facturas-venta/'+encodeURIComponent(lab.cases.invoiceNumero));
  await page.getByLabel('Lectura',{exact:true}).selectOption('false');await page.getByRole('button',{name:'Filtrar',exact:true}).click();await expect(page).toHaveURL(/soloNoLeidas=false/);
  await page.goto('/notificaciones?soloNoLeidas=true');await row.getByRole('button',{name:'Marcar como leída',exact:true}).click();await expect(row).toHaveCount(0);
  await page.getByRole('button',{name:'Marcar todas las recibidas hasta ahora',exact:true}).click();await expect(page.locator('[data-ax-notificacion]')).toHaveCount(0);
  // A new GET verifies persisted read state, not a transient DOM removal.
  await page.reload();await expect(page.getByText('No hay notificaciones con este filtro.',{exact:true})).toBeVisible();
  await page.screenshot({path:test.info().outputPath('T2-B05-nojs-persisted.png'),fullPage:true});
 } finally {await context.close();}
});
