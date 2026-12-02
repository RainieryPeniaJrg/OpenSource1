/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';

function ownedClient(){
 const lab=JSON.parse(fs.readFileSync(process.env.AXION_LAB_RECEIPT,'utf8'));
 const handle=process.env.AXION_LAB_CREDENTIALS_FILE;
 const info=fs.lstatSync(handle);
 if(handle!==lab.credentialsHandle||!info.isFile()||(info.mode&0o777)!==0o600||info.uid!==process.getuid())throw Error('Private credentials required');
 const credentials=JSON.parse(fs.readFileSync(handle,'utf8'));
 const id=lab.resources.cliente;
 if(!/^[a-f0-9]{64}$/.test(id)||credentials.clienteId!==id||credentials.owner!==lab.owner||credentials.run!==lab.run||credentials.source!==lab.source.sha256)throw Error('Client fixture binding mismatch');
 const actual=JSON.parse(execFileSync('docker',['inspect','--format','{{json .Config.Labels}}',id],{encoding:'utf8'}));
 if(actual['axion.ampliacion.owner']!==lab.owner||actual['axion.ampliacion.run']!==lab.run||actual['axion.ampliacion.source']!==lab.source.sha256)throw Error('Live client fixture binding mismatch');
 return {lab,credentials};
}

async function loginAs(page,account){
 await page.goto('/cliente/acceso');
 try{
  await page.evaluate(({userNameOrEmail,password})=>{
   document.getElementById('UserNameOrEmail').value=userNameOrEmail;
   document.getElementById('Password').value=password;
  },account);
 }catch{throw Error('Private synthetic login entry failed');}
 await page.getByRole('button',{name:'Entrar',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
}

test('T6_R3_ActiveClientSessionReplacedInSameContext', async ({browser})=>{
 const {lab,credentials}=ownedClient();
 const opts={baseURL:lab.urls.erp,ignoreHTTPSErrors:false};
 const [a,b,old]=await Promise.all([browser.newContext(opts),browser.newContext(opts),browser.newContext(opts)]);
 const ticket=async c=>(await c.cookies()).find(x=>x.name==='AxionERP.Cliente.Auth');
 async function subject(page,key){
  const expected=credentials.subjectPseudonyms?.[key];
  expect(typeof expected==='string'&&/^[A-F0-9]{16}$/.test(expected)).toBe(true);
  await expect.poll(async()=>await page.locator('[data-cliente-subject]').textContent()===expected).toBe(true);
 }
 try{
  const p=await a.newPage(),q=await b.newPage(),stale=await old.newPage();
  await loginAs(p,credentials.accounts.administrador); await subject(p,'administrador');
  await loginAs(q,credentials.accounts.supervisor); await subject(q,'supervisor');
  const previous=await ticket(a); const bTicket=await ticket(b);
  expect(Boolean(previous&&bTicket&&previous.value!==bTicket.value)).toBe(true);
  await old.addCookies([previous]);
  await stale.goto('/cliente/'); await subject(stale,'administrador');
  await loginAs(p,credentials.accounts.vendedor); await subject(p,'vendedor');
  const replacement=await ticket(a); expect(Boolean(replacement&&replacement.value!==previous.value)).toBe(true);
  await stale.goto('/cliente/'); await expect(stale).toHaveURL(/\/cliente\/acceso\?returnUrl=/);
  await expect(stale.locator('[data-cliente-subject]')).toHaveCount(0);
  await q.reload(); await subject(q,'supervisor'); expect((await ticket(b))?.value===bTicket.value).toBe(true);
  await p.reload(); await subject(p,'vendedor');
 }finally{await Promise.all([a.close(),b.close(),old.close()]);}
});

test('T6_F6_06_EmptyCatalogueBeforeProductSeedAndSeededControl', async ({page})=>{
 const {credentials}=ownedClient();
 const p=await page.goto('/cliente/acceso');
 expect(p.status()).toBe(200);
 expect(Boolean((await p.securityDetails())?.protocol)).toBe(true);
 await loginAs(page,credentials.accounts.administrador);
 const mode=process.env.AXION_REVIEW_CATALOGUE;
 if(mode==='empty'){
  await expect(page.getByRole('heading',{name:'Catálogo vacío',exact:true})).toBeVisible();
  await expect(page.getByRole('status')).toContainText('0 resultados');
  await expect(page.locator('[data-producto]')).toHaveCount(0);
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(new URL(page.url()).search).toBe('');
 }else if(mode==='seeded'){
  await expect(page.locator('[data-producto]').first()).toBeVisible();
  await expect(page.getByRole('heading',{name:'Catálogo vacío',exact:true})).toHaveCount(0);
  await expect(page.getByRole('alert')).toHaveCount(0);
 }else throw Error('Explicit catalog phase required');
});

for (const [code, notice] of [[401,'La sesión ha vencido'], [403,'Acceso a notificaciones denegado']]) {
 test(`T6_R4_DeployedPollingAnnounces503Then${code}`, async ({page})=>{
  await page.clock.install();
  const replies=[503,503,code]; let requests=0;
  // Only the summary response is controlled. SSR, session, JS asset, browser and TLS are real.
  await page.route('**/notificaciones/resumen',route=>{
   requests++;
   return route.fulfill({status:replies.shift()??500,contentType:'application/json',body:'{}'});
  });
  await page.goto('/notificaciones');
  await expect(page.locator('#notificaciones-title')).toBeVisible();
  const root=page.locator('[data-ax-notificaciones]');
  const live=root.locator('[data-ax-notificaciones-live]');
  const count=root.locator('[data-ax-notificaciones-count]');
  expect(await count.textContent()).toMatch(/^\d+$/);
  await live.evaluate(node=>{
   window.t6ReviewAnnouncements=[];
   new MutationObserver(()=>window.t6ReviewAnnouncements.push(node.textContent)).observe(node,{childList:true,subtree:true,characterData:true});
   const filter=document.querySelector('select'); filter.focus(); window.t6ReviewFocus=filter;
  });
  await page.clock.runFor(15000);
  await expect(live).toHaveText('Resumen no disponible'); await expect(count).toHaveText('');
  await page.clock.runFor(15000); await expect.poll(()=>requests).toBe(2);
  expect(await page.evaluate(()=>window.t6ReviewAnnouncements)).toEqual(['Resumen no disponible']);
  await page.clock.runFor(15000); await expect(live).toHaveText(notice); await expect(count).toHaveText('');
  await expect(root.locator('[data-ax-notificaciones-status]')).toHaveText(notice);
  await expect(page.locator('[data-ax-notificaciones-protected]')).toBeHidden();
  await page.clock.runFor(30000);
  expect(requests).toBe(3);
  expect(await page.evaluate(()=>window.t6ReviewAnnouncements)).toEqual(['Resumen no disponible',notice]);
  expect(await page.evaluate(()=>document.activeElement===window.t6ReviewFocus)).toBe(true);
 });
}
