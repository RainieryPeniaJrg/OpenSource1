/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {execFileSync,spawnSync} from 'node:child_process';

// Future genuine T4/T6 lab ONLY. No mocked API, demos, skips or credential-bearing traces.
// Source/syntax existence is not execution evidence. See T3 handoff for the receipt contract.
test.use({storageState:{cookies:[],origins:[]},trace:'off',screenshot:'off',video:'off'});
let lab,credentials;
function safePrivateJson(file,max=65536){
 try{
  if(!file||!path.isAbsolute(file))throw Error();
  const stat=fs.lstatSync(file);
  if(!stat.isFile()||stat.isSymbolicLink()||(stat.mode&0o777)!==0o600||stat.size>max||stat.uid!==process.getuid())throw Error();
  return JSON.parse(fs.readFileSync(file,'utf8'));
 }catch{throw Error('Private owned lab input unavailable or invalid');}
}
function admitClient(){
 const receipt=safePrivateJson(process.env.AXION_LAB_RECEIPT,1048576);
 const owner=process.env.AXION_LAB_OWNER,run=process.env.AXION_RUN_ID;
 if(receipt.owner!==owner||String(receipt.run)!==run||receipt.scope!=='ampliacion-r1'||receipt.cliente?.enabled!==true)throw Error('Genuine enabled client lab required');
 const id=receipt.resources?.cliente;
 if(!/^[a-f0-9]{64}$/.test(id||'')||Object.entries(receipt.resources).some(([k,v])=>k!=='cliente'&&v===id))throw Error('Exact distinct client resource required');
 let actual;try{[actual]=JSON.parse(execFileSync('docker',['inspect',id],{encoding:'utf8',maxBuffer:1048576}));}catch{throw Error('Client resource live inspection failed');}
 if(actual.Id!==id||actual.State?.Running!==true||actual.Config?.Labels?.['axion.ampliacion.owner']!==owner||actual.Config?.Labels?.['axion.ampliacion.run']!==run||actual.Config?.Labels?.['axion.ampliacion.source']!==receipt.source?.sha256)throw Error('Client ownership/run/source mismatch');
 if(Object.values(actual.NetworkSettings?.Ports||{}).some(x=>x?.length))throw Error('Client must not publish direct ports');
 if(receipt.cliente.url!==receipt.urls.erp+'cliente/'||process.env.AXION_CLIENTE_URL!==receipt.cliente.url)throw Error('Exact receipt-bound client URL required');
 if(!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(receipt.cases?.productoId||'')||receipt.cases.productoId==='00000000-0000-0000-0000-000000000000'||!receipt.cases.productoCodigo||!receipt.cases.productoNombre)throw Error('Real owned seeded product required');
 return receipt;
}
test.beforeAll(()=>{
 lab=admitClient();credentials=safePrivateJson(process.env.AXION_LAB_CREDENTIALS_FILE);
 if(credentials.owner!==lab.owner||String(credentials.run)!==String(lab.run)||credentials.clienteId!==lab.resources.cliente||credentials.source!==lab.source.sha256)throw Error('Synthetic lab credentials not bound to this runtime');
 for(const key of ['administrador','supervisor','ejecutor','vendedor','sinConsulta','inactivo']){
  const account=credentials.accounts?.[key];if(typeof account?.userNameOrEmail!=='string'||!account.userNameOrEmail||typeof account.password!=='string'||!account.password)throw Error('Complete synthetic account matrix required');
 }
});
test.beforeEach(()=>{admitClient();});

function assertPrivate(value,forbidden){
 const text=typeof value==='string'?value:JSON.stringify(value);
 if(forbidden.some(secret=>secret&&text.includes(secret))||/eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/.test(text))throw Error('Browser secret invariant failed (values withheld)');
}
function auditOwnedLogsAndArtifacts(forbidden){
 for(const key of ['cliente','api']){
  const id=lab.resources[key];let actual;
  try{[actual]=JSON.parse(execFileSync('docker',['inspect',id],{encoding:'utf8',maxBuffer:1048576}));}catch{throw Error('Owned log resource unavailable');}
  if(actual.Id!==id||actual.Config?.Labels?.['axion.ampliacion.owner']!==lab.owner||actual.Config?.Labels?.['axion.ampliacion.run']!==String(lab.run)||actual.Config?.Labels?.['axion.ampliacion.source']!==lab.source.sha256)throw Error('Owned log identity drift');
  const result=spawnSync('docker',['logs',id],{encoding:'utf8',maxBuffer:16*1048576,stdio:['ignore','pipe','pipe']});
  if(result.status!==0||result.error)throw Error('Complete owned logs unavailable');
  assertPrivate(result.stdout,forbidden);assertPrivate(result.stderr,forbidden);
 }
 const directory=test.info().outputDir;
 if(fs.existsSync(directory))for(const name of fs.readdirSync(directory)){
  const file=path.join(directory,name),stat=fs.lstatSync(file);
  if(stat.isSymbolicLink()||!stat.isFile()||stat.size>16*1048576)throw Error('Unexpected evidence target');
  // Binary scans do not claim OCR/pixel review; T6 must inspect the actual capture pixels separately.
  assertPrivate(fs.readFileSync(file).toString('utf8'),forbidden);
 }
}
function observe(page){
 const logs=[],bodies=[];let badHeader=false;
 page.on('console',message=>logs.push(message.text()));page.on('pageerror',()=>logs.push('browser-script-error'));
 page.on('request',request=>{if(request.headers().authorization)badHeader=true;});
 page.on('response',response=>{
  const type=response.headers()['content-type']||'';
  if(/json|javascript|text\//.test(type))bodies.push(response.text().catch(()=>''));
 });
 return async()=>{
  try{
  const forbidden=Object.values(credentials.accounts).map(x=>x.password);
  const state=await page.evaluate(()=>({html:document.documentElement.outerHTML,url:location.href,local:{...localStorage},session:{...sessionStorage},scripts:[...document.scripts].map(s=>s.src)}));
  assertPrivate(state,forbidden);assertPrivate(logs,forbidden);assertPrivate(await Promise.all(bodies),forbidden);assertPrivate(await page.context().cookies(),forbidden);
  auditOwnedLogsAndArtifacts(forbidden);
  expect(badHeader).toBe(false);expect(logs.includes('browser-script-error')).toBe(false);
  const pathname=new URL(state.url).pathname;
  if(pathname==='/cliente'||pathname.startsWith('/cliente/'))expect(state.scripts.every(x=>!x.includes('_framework/blazor'))).toBe(true);
  }catch{
   // Fail the check, but prevent automatic failure-context snapshots from exporting a secret.
   // This does NOT convert a leak into a pass or suppress its case failure.
   try{await page.evaluate(()=>document.documentElement.replaceChildren());}catch{}
   throw Error('NoBrowserSecrets failed; sensitive values and failure DOM withheld');
  }
 };
}
async function login(page,key='administrador',destination='/cliente/acceso'){
 await page.goto(destination);await expect(page.getByRole('heading',{name:'Acceso a Consulta'})).toBeVisible();
 // Never pass credential strings into assertion messages/locator call errors/reporters.
 try{
  await page.evaluate(account=>{
   for(const [id,value]of [['UserNameOrEmail',account.userNameOrEmail],['Password',account.password]]){
    const input=document.getElementById(id);if(!input)throw Error('Input unavailable');
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,value);input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));
   }
  },credentials.accounts[key]);
 }catch{throw Error('Credential entry failed (values withheld)');}
 await page.getByRole('button',{name:'Entrar',exact:true}).click();
}
async function catalogReady(page){await expect(page.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();await expect(page.locator(`[data-producto="${lab.cases.productoId}"]`)).toBeVisible();}
async function logout(page){await page.getByRole('button',{name:'Salir del cliente',exact:true}).click();await expect(page).toHaveURL(new URL('/cliente/acceso',lab.urls.erp).href);}
async function safeCapture(page,id){await expect(page.locator('input[type=password]')).toHaveCount(0);await page.screenshot({path:test.info().outputPath(id+'.png'),fullPage:true});}

// Additive T4/T6 metadata, checked ONLY by B01/B07. Producer must bind both strings
// losslessly to the real owned productoId state and receipt source/owner/run; no defaults.
async function numericFilterState(page,submit=false){
 const price=lab.cases.productoPrecioVentaInvariant,minimum=lab.cases.productoExistenciaMinimaInvariant;
 for(const value of [price,minimum])if(typeof value!=='string'||!/^[0-9]+(?:\.[0-9]+)?$/.test(value))throw Error('Genuine owned invariant numeric case metadata required');
 // Never infer criteria from localized display text or coerce decimal strings through Number.
 if(submit){
  await page.getByLabel('Código',{exact:true}).fill(lab.cases.productoCodigo);
  await page.getByLabel('Precio de venta',{exact:true}).fill(price);
  await page.getByLabel('Existencia',{exact:true}).fill(minimum);
  await page.getByRole('button',{name:'Filtrar',exact:true}).click();
 }
 await catalogReady(page);await expect(page.getByRole('alert')).toHaveCount(0);
 await expect(page.locator(`[data-producto="${lab.cases.productoId}"]`)).toContainText(lab.cases.productoNombre);
 const query=new URL(page.url()).searchParams;
 for(const [label,name,value] of [['Código','codigo',lab.cases.productoCodigo],['Precio de venta','precioVenta',price],['Existencia','existencia',minimum]]){
  expect(query.get(name)).toBe(value);await expect(page.getByLabel(label,{exact:true})).toHaveValue(value);
 }
}

test('CLIENTE-B01_LoginCatalogFichaFiltersReturnLogout',async({page})=>{
 const audit=observe(page);await login(page);await catalogReady(page);
 const row=page.locator(`[data-producto="${lab.cases.productoId}"]`);await expect(row).toContainText(lab.cases.productoNombre);
 await page.getByLabel('Código',{exact:true}).fill(lab.cases.productoCodigo);await page.getByRole('button',{name:'Filtrar',exact:true}).click();await catalogReady(page);
 await numericFilterState(page,true);
 const filtered=page.url();await row.getByRole('link').click();await expect(page).toHaveURL(/\/cliente\/productos\/[a-f0-9-]+\?returnUrl=/i);
 expect(new URL(page.url()).searchParams.get('returnUrl')).toBe(new URL(filtered).pathname+new URL(filtered).search);
 await expect(page.getByRole('heading',{name:lab.cases.productoNombre,exact:true})).toBeVisible();await expect(page.getByText('Precio de venta',{exact:true})).toBeVisible();
 await audit();await safeCapture(page,'CLIENTE-B01-ficha-ready');await page.getByRole('link',{name:'Volver al catálogo'}).click();expect(page.url()).toBe(filtered);await catalogReady(page);await numericFilterState(page);
 await page.goBack();await expect(page.getByRole('heading',{name:lab.cases.productoNombre,exact:true})).toBeVisible();await page.goForward();await catalogReady(page);await numericFilterState(page);
 await page.reload();await expect(page.getByLabel('Código',{exact:true})).toHaveValue(lab.cases.productoCodigo);await numericFilterState(page);await audit();await logout(page);
 await page.goto('/cliente/');await expect(page).toHaveURL(/\/cliente\/acceso\?returnUrl=/);
});

test('CLIENTE-B02_ClienteLogoutPreservesErp',async({browser})=>{
 const context=await browser.newContext({baseURL:lab.urls.erp,storageState:lab.browser.storageState,ignoreHTTPSErrors:false});
 try{const page=await context.newPage();const audit=observe(page);await page.goto('/notificaciones');await expect(page.locator('#notificaciones-title')).toBeVisible();
  await login(page);await catalogReady(page);await audit();await logout(page);
  await page.goto('/notificaciones');await expect(page.locator('#notificaciones-title')).toBeVisible();expect(new URL(page.url()).pathname).toBe('/notificaciones');await audit();
 }finally{await context.close();}
});

test('CLIENTE-B03_ErpClearSiteDataRequiresClientRelogin',async({browser})=>{
 const context=await browser.newContext({baseURL:lab.urls.erp,storageState:lab.browser.storageState,ignoreHTTPSErrors:false});
 try{
  const page=await context.newPage();await login(page);await catalogReady(page);
  await page.goto('/notificaciones');await expect(page.locator('#notificaciones-title')).toBeVisible();
  const form=page.locator('form[action="/account/logout"]');if(await form.count()!==1)throw Error('Actual ERP logout form required; no invented proxy login');
  const responsePromise=page.waitForResponse(r=>new URL(r.url()).pathname==='/account/logout'&&r.request().method()==='POST');
  await form.getByRole('button').click();const response=await responsePromise;
  expect((await response.allHeaders())['clear-site-data']).toBe('"cache", "cookies", "storage"');
  await page.goto('/cliente/');await expect(page).toHaveURL(/\/cliente\/acceso\?returnUrl=/);await expect(page.getByRole('heading',{name:'Acceso a Consulta'})).toBeVisible();
  expect((await context.cookies()).some(c=>c.name==='AxionERP.Cliente.Auth')).toBe(false);
  await login(page);await catalogReady(page);
 }finally{await context.close();}
});

test('CLIENTE-B04_NoBrowserSecrets',async({page})=>{
 const audit=observe(page);await login(page);await catalogReady(page);await audit();
 const cookies=await page.context().cookies();const auth=cookies.find(x=>x.name==='AxionERP.Cliente.Auth'),csrf=cookies.find(x=>x.name==='AxionERP.Cliente.Antiforgery');
 expect(Boolean(auth&&csrf)).toBe(true);for(const cookie of [auth,csrf])expect(cookie.secure&&cookie.httpOnly&&cookie.sameSite==='Lax'&&cookie.path==='/cliente').toBe(true);
 await page.locator(`[data-producto="${lab.cases.productoId}"]`).getByRole('link').click();await expect(page.getByRole('heading',{name:lab.cases.productoNombre,exact:true})).toBeVisible();await audit();
 await logout(page);await audit();
});

for(const key of ['administrador','supervisor','ejecutor','vendedor','sinConsulta','inactivo'])test(`CLIENTE-B05_Role_${key}`,async({page})=>{
 await login(page,key);
 if(key==='inactivo'){await expect(page.getByRole('alert')).toContainText('No se pudo iniciar sesión');await page.goto('/cliente/');await expect(page).toHaveURL(/\/cliente\/acceso\?returnUrl=/);}
 else if(key==='sinConsulta'){await expect(page.getByRole('heading',{name:'Sin permiso de consulta'})).toBeVisible();await expect(page.locator('[data-producto]')).toHaveCount(0);expect(new URL(page.url()).pathname).toBe('/cliente/');}
 else await catalogReady(page);
});

test('CLIENTE-B05_PrefixErrorsCsrfReturnAndHttps',async({page,request})=>{
 await page.goto('/cliente');await expect(page).toHaveURL(new URL('/cliente/',lab.urls.erp).href+'acceso?returnUrl=%2Fcliente%2F');
 for(const suffix of ['clientes','clientex']){const response=await request.get('/'+suffix,{maxRedirects:0});expect(response.headers().location?.includes('/cliente/')).not.toBe(true);}
 const csrfResponse=await request.post('/cliente/acceso',{form:{UserNameOrEmail:'synthetic-invalid',Password:'invalid'}});expect(csrfResponse.status()).toBe(400);
 await login(page);await catalogReady(page);
 for(const missing of ['not-a-guid','00000000-0000-0000-0000-000000000000']){const response=await page.goto('/cliente/productos/'+missing);expect(response.status()).toBe(404);}
 const response=await page.goto('/cliente/?pagina=invalid');expect(response.status()).toBe(400);await expect(page.getByRole('heading',{name:'Revisa los filtros y la página solicitada.'})).toBeVisible();
 await page.goto('/cliente/?codigo=NO-MATCH-'+lab.run);await expect(page.getByRole('heading',{name:'Sin coincidencias'})).toBeVisible();await page.getByRole('link',{name:'Limpiar filtros'}).click();await catalogReady(page);
 await logout(page);await login(page,'administrador','/cliente/acceso?returnUrl=https%3A%2F%2Fevil.invalid%2F');await catalogReady(page);expect(new URL(page.url()).origin).toBe(new URL(lab.urls.erp).origin);
 // TLS is verified by the real browser with ignoreHTTPSErrors:false and owned CA; no HTTP fallback.
 expect(new URL(page.url()).protocol).toBe('https:');const details=await (await page.goto('/cliente/')).securityDetails();expect(Boolean(details&&details.protocol)).toBe(true);
});

test('CLIENTE-B06_RealApiOutageRecoveryKeepsSessionAndFilters',async({page})=>{
 const audit=observe(page);await login(page);await catalogReady(page);
 // Future T6 side effect on ONLY the exact, live, receipt-owned API container. No live service now.
 const id=lab.resources.api;
 function verifyApi(running){
  let actual;try{[actual]=JSON.parse(execFileSync('docker',['inspect',id],{encoding:'utf8',maxBuffer:1048576}));}catch{throw Error('Owned API inspection failed');}
  if(actual.Id!==id||actual.State?.Running!==running||actual.Config?.Labels?.['axion.ampliacion.owner']!==lab.owner||actual.Config?.Labels?.['axion.ampliacion.run']!==String(lab.run)||actual.Config?.Labels?.['axion.ampliacion.source']!==lab.source.sha256)throw Error('API ownership/run/source drift');
 }
 if(lab.cliente.allowOwnedApiOutage!==true)throw Error('Explicit owned API outage case admission required');
 verifyApi(true);
 try{
  execFileSync('docker',['stop','--time','5',id],{stdio:'ignore',timeout:20000});verifyApi(false);
  const response=await page.goto('/cliente/?codigo='+encodeURIComponent(lab.cases.productoCodigo));expect(response.status()).toBe(503);
  await expect(page.getByRole('heading',{name:'Servicio no disponible'})).toBeVisible();await expect(page.locator('[data-producto]')).toHaveCount(0);
  await expect(page.getByLabel('Código',{exact:true})).toHaveValue(lab.cases.productoCodigo);await audit();
 }finally{
  verifyApi(false);execFileSync('docker',['start',id],{stdio:'ignore',timeout:20000});verifyApi(true);
 }
 await expect(async()=>{await page.reload();await catalogReady(page);}).toPass({timeout:30000,intervals:[500,1000,2000]});
 await audit();await logout(page);
});

test('CLIENTE-B07_RealServerPaginationSharedUrlAndNoJs',async({page,browser})=>{
 const audit=observe(page);await login(page);await catalogReady(page);
 await numericFilterState(page,true);const numericUrl=page.url();
 await page.locator(`[data-producto="${lab.cases.productoId}"]`).getByRole('link').click();
 await expect(page.getByRole('heading',{name:lab.cases.productoNombre,exact:true})).toBeVisible();
 expect(new URL(page.url()).searchParams.get('returnUrl')).toBe(new URL(numericUrl).pathname+new URL(numericUrl).search);
 await page.getByRole('link',{name:'Volver al catálogo'}).click();expect(page.url()).toBe(numericUrl);await numericFilterState(page);await audit();
 // Clear the single-product numeric query BEFORE the original genuine multi-page/noJS journey.
 await page.getByRole('link',{name:'Limpiar filtros',exact:true}).click();await catalogReady(page);
 for(const [label,name] of [['Código','codigo'],['Precio de venta','precioVenta'],['Existencia','existencia']]){
  await expect(page.getByLabel(label,{exact:true})).toHaveValue('');expect(new URL(page.url()).searchParams.has(name)).toBe(false);
 }
 if(!Number.isSafeInteger(lab.cases.catalogTotal)||lab.cases.catalogTotal<21)throw Error('Owned seeded multi-page catalog required');
 await expect(page.getByRole('status')).toContainText(lab.cases.catalogTotal+' resultados');
 await page.getByRole('link',{name:'Siguiente',exact:true}).click();await expect(page).toHaveURL(/pagina=2/);
 await expect(page.locator('[data-producto]').first()).toBeVisible();const shared=page.url();await audit();
 const context=await browser.newContext({baseURL:lab.urls.erp,storageState:await page.context().storageState(),javaScriptEnabled:false,ignoreHTTPSErrors:false});
 try{
  const nojs=await context.newPage();await nojs.goto(shared);await expect(nojs.locator('[data-producto]').first()).toBeVisible();
  await nojs.locator('[data-producto]').first().getByRole('link').click();await expect(nojs.getByRole('link',{name:'Volver al catálogo'})).toBeVisible();
  await nojs.getByRole('link',{name:'Volver al catálogo'}).click();expect(nojs.url()).toBe(shared);
  await nojs.getByRole('link',{name:'Anterior',exact:true}).click();await expect(nojs).toHaveURL(/pagina=1/);await expect(nojs.locator('[data-producto]').first()).toBeVisible();
  await safeCapture(nojs,'CLIENTE-B07-nojs-server-page-ready');await logout(nojs);
 }finally{await context.close();}
});

for(const theme of ['light','dark'])for(const width of [375,1280])test(`CLIENTE-B05_KeyboardResponsive_${theme}_${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.emulateMedia({colorScheme:theme,reducedMotion:'reduce'});await login(page);await catalogReady(page);
 await page.keyboard.press('Tab');await page.getByLabel('Nombre',{exact:true}).focus();
 expect(await page.getByLabel('Nombre',{exact:true}).evaluate(el=>{const s=getComputedStyle(el);return document.activeElement===el&&s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>0;})).toBe(true);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 expect(await page.evaluate(()=>document.fonts.check('400 16px Inter'))).toBe(true);
 await safeCapture(page,`CLIENTE-B05-${theme}-${width}-catalog-ready`);
 await page.locator(`[data-producto="${lab.cases.productoId}"]`).getByRole('link').click();await expect(page.getByRole('heading',{name:lab.cases.productoNombre,exact:true})).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await safeCapture(page,`CLIENTE-B05-${theme}-${width}-ficha-ready`);
 // CSS zoom is labelled, not passed off as native browser zoom/device certification.
 await page.evaluate(()=>document.documentElement.style.zoom='2');expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await safeCapture(page,`CLIENTE-B05-${theme}-${width}-csszoom2`);
});
