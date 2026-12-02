/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
import https from 'node:https';
import path from 'node:path';
import {execFileSync} from 'node:child_process';

test.use({trace:'off',screenshot:'off',video:'off'});
const lab=JSON.parse(fs.readFileSync(process.env.AXION_LAB_RECEIPT,'utf8'));
const credentials=JSON.parse(fs.readFileSync(process.env.AXION_LAB_CREDENTIALS_FILE,'utf8'));
const out=process.env.AXION_JOURNEY_DIR;
function checkpoint(stage,safe={}){fs.appendFileSync(path.join(out,'browser-stepwise.jsonl'),JSON.stringify({stage,epoch:Date.now(),...safe})+'\n',{mode:0o600});}
function checked(value){checkpoint('before-native-assertion',{source:new Error().stack.split('\n')[2].trim()});return expect(value);}
function sql(query){
 const code='import sys,json;from pathlib import Path;sys.path.insert(0,str(Path.cwd()/"scripts"));from parte3 import runtime;c=json.loads(Path(sys.argv[1]).read_text());print(runtime.sql(c,Path(sys.argv[1]).parents[1],"axion_app",sys.argv[2]).strip())';
 return execFileSync('python3',['-c',code,lab.fixtureConfigHandle,query],{cwd:path.resolve('../..'),encoding:'utf8'}).trim();
}
async function login(page,key='administrador',client=false){
 await page.goto(client?'/cliente/acceso':'/account/login');
 try{await page.evaluate(({account,client})=>{
  for(const [id,value] of [[client?'UserNameOrEmail':'userNameOrEmail',account.userNameOrEmail],[client?'Password':'password',account.password]]){
   const el=document.getElementById(id);if(!el)throw Error('Field missing');el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));
  }
 },{account:credentials.accounts[key],client});}catch{throw Error('Private credential entry failed; values withheld');}
 await page.getByRole('button',{name:client?'Entrar':/Iniciar sesión/i,exact:client}).click();
}
test('SaleToReadAndReplayKeepsFirstRead_UIPosting',async({page})=>{
 const before={outbox:sql('SELECT count(*) FROM "IntegrationOutbox";'),stock:sql('SELECT coalesce(sum("Cantidad"),0)::text FROM "MovimientosProducto";'),counts:Object.fromEntries(['FacturasVenta','MovimientosCliente','MovimientosProducto','IntegrationOutbox','IntegrationInbox','NotificacionesVenta','NotificacionesVentaLecturas'].map(t=>[t,sql('SELECT count(*) FROM "'+t+'";')]))};
 fs.writeFileSync(path.join(out,'ui-journey-BEFORE.json'),JSON.stringify({nativeId:test.info().title,before,epoch:Date.now(),beforeAnyUiBusinessEffect:true},null,2),{mode:0o600});
 const stamp=Date.now().toString(36).toUpperCase(),name='T6 UI empresarial '+stamp,code='T6U'+stamp;
 checkpoint('before-ui-customer-create');await page.goto('/clientes/nuevo');await page.locator('[name="Input.NombreComercial"]').fill(name);await page.getByTestId('guardar').click();await checked(page).toHaveURL(/ok=created/);
 checkpoint('before-ui-product-create');await page.goto('/productos/nuevo');await page.locator('[name="Input.Codigo"]').fill(code);await page.locator('[name="Input.Nombre"]').fill('T6 UI producto '+stamp);await page.locator('[name="Input.PrecioVentaTexto"]').fill('100');await page.getByTestId('guardar').click();await checked(page).toHaveURL(/ok=created/);
 const id=sql(`SELECT "Id" FROM "Productos" WHERE "Codigo"='${code}';`),buyer=sql(`SELECT "Id" FROM "SociosNegocio" WHERE "NombreComercial"='${name}';`);
 checked(id).toMatch(/^[a-f0-9-]{36}$/);checked(buyer).toMatch(/^[a-f0-9-]{36}$/);
 // Opening stock goes through the real supported inventory API, never a business SQL insert.
 // Credentials stay in this process and HTTPS request context; no assertions/logging of tokens.
 const auth=await page.request.post(lab.urls.api+'api/auth/login',{data:{userNameOrEmail:credentials.accounts.administrador.userNameOrEmail,password:credentials.accounts.administrador.password}});
 if(auth.status()!==200)throw Error('Private API authentication failed');const token=(await auth.json()).accessToken;
 async function api(url,data){const r=await page.request[data?'post':'get'](lab.urls.api+url,{headers:{Authorization:'Bearer '+token},...(data?{data}:{})});if(!r.ok())throw Error('Owned stock API rejected '+r.status());return r.status()===204?null:await r.json();}
 const product=await api('api/productos/'+id),warehouses=await api('api/almacenes'),templates=await api('api/diarios-inventario/plantillas');
 const items=x=>Array.isArray(x)?x:x.items;
 const warehouse=items(warehouses)[0],template=items(templates).find(x=>x.codigo==='ARTICULO'),today=new Date().toISOString().slice(0,10);
 checkpoint('before-real-inventory-opening',{productoId:id});const batch=await api('api/diarios-inventario/lotes',{plantillaDiarioId:template.id,codigo:code,nombre:'T6 own stock',bloqueado:false});
 await api(`api/diarios-inventario/lotes/${batch.id}/lineas`,{fechaRegistro:today,fechaDocumento:today,tipoMovimiento:3,productoId:id,almacenId:warehouse.id,unidadMedidaId:product.unidadMedidaBaseId,cantidad:30,costoUnitario:50});await api(`api/diarios-inventario/lotes/${batch.id}/registrar`,{});
 checkpoint('before-draft-save');await page.goto('/facturas-venta/nueva');await page.locator('[name="AddInput.SocioNegocioId"]').selectOption(buyer);await page.locator('[name="AddInput.AlmacenId"]').selectOption(warehouse.id);await page.getByTestId('guardar').click();await checked(page).toHaveURL(/facturas-venta\/borradores\/[^/?]+/);
 const draftId=new URL(page.url()).pathname.split('/').at(-1);checked(sql('SELECT count(*) FROM "IntegrationOutbox";')).toBe(before.outbox);
 checkpoint('before-draft-line-save',{draftId});await page.goto(`/facturas-venta/borradores/${draftId}?tipo=1&addProductoId=${id}`);await page.locator('[name="AddInput.CantidadTexto"]').fill('2');await page.locator('[name="AddInput.PrecioUnitarioTexto"]').fill('100');await page.getByRole('button',{name:'Agregar línea',exact:true}).click();await checked(page.getByTestId('tabla-lineas')).toContainText(code);
 checked(sql('SELECT count(*) FROM "IntegrationOutbox";')).toBe(before.outbox);
 fs.writeFileSync(path.join(out,'ui-before-liberar.json'),JSON.stringify({draftId,beforeOutbox:before.outbox,actualOutbox:sql('SELECT count(*) FROM "IntegrationOutbox";'),stage:'before-liberar',epoch:Date.now()},null,2),{mode:0o600});
 checkpoint('before-ui-liberar',{draftId});await page.getByRole('button',{name:'Liberar',exact:true}).click();await checked(page.getByRole('button',{name:'Reabrir',exact:true})).toBeVisible();
 checked(sql('SELECT count(*) FROM "IntegrationOutbox";')).toBe(before.outbox);
 fs.writeFileSync(path.join(out,'ui-liberar-noevent.json'),JSON.stringify({draftId,outbox:sql('SELECT count(*) FROM "IntegrationOutbox";'),guardarNoEvent:true,liberarNoEvent:true},null,2),{mode:0o600});
 checkpoint('before-ui-postear',{draftId});await page.getByRole('link',{name:'Postear',exact:true}).click();await page.getByRole('button',{name:'Sí, postear',exact:true}).click();await checked(page).toHaveURL(/\/facturas-venta\/[^/]+\?ok=posteada/);
 const posted=await api('api/facturas-venta/borradores/'+draftId),invoice=posted.facturaVentaNumero;
 const event=sql(`SELECT "Id" FROM "IntegrationOutbox" WHERE "Payload"->>'facturaId'='${invoice}';`),ventaId=sql(`SELECT "Payload"->>'ventaId' FROM "IntegrationOutbox" WHERE "Id"='${event}';`);
 checkpoint('ui-post-confirmed-before-ledger-assertions',{draftId,ventaId,facturaIdLegal:invoice,EventId:event});
 await checked(page.locator('main')).toContainText(invoice);checked((await api('api/productos/'+id)).existencia).toBe(28);checked(event).toMatch(/^[a-f0-9-]{36}$/);
 checkpoint('before-consumer-notice-assertion',{EventId:event});await expect.poll(()=>sql(`SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"='${event}';`),{timeout:90000}).toBe('1');
 checked(sql(`SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"='${event}';`)).toBe('1');
 const cxcRaw=sql(`SELECT "ImporteOriginal"::text FROM "MovimientosCliente" WHERE "NumeroDocumento"='${invoice}';`);
 checkpoint('before-exact-cxc-assertions',{facturaIdLegal:invoice,cxcRaw});
 checked(sql(`SELECT count(*) FROM "MovimientosCliente" WHERE "NumeroDocumento"='${invoice}';`)).toBe('1');
 checked(sql(`SELECT count(*) FROM "MovimientosCliente" WHERE "NumeroDocumento"='${invoice}' AND "ImporteOriginal"=236.00;`)).toBe('1');
 await page.goto('/reporteria/empresarial?tipo=ventas&clienteId='+buyer+'&productoId='+id+'&desde='+today+'&hasta='+today);await checked(page.locator('main table')).toBeVisible();await checked(page.locator('main')).toContainText(invoice);
 fs.writeFileSync(path.join(out,'ui-journey-correlation.json'),JSON.stringify({nativeId:test.info().title,draftId,ventaId,facturaIdLegal:invoice,EventId:event,productoId:id,buyer,before,cxcRaw,cxcExactNumeric236:true,stockAfter:'28',inbox:1,notice:1,guardarNoEvent:true,liberarNoEvent:true},null,2),{mode:0o600});
});
test('ClientTwoContextsTabsLoginSwitchRestartAndCrossLogout',async({browser})=>{
 const a=await browser.newContext({baseURL:lab.urls.erp,storageState:{cookies:[],origins:[]}}),b=await browser.newContext({baseURL:lab.urls.erp,storageState:{cookies:[],origins:[]}});
 try{
  const pa=await a.newPage(),pb=await b.newPage();await login(pa,'administrador',true);await expect(pa.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();await login(pb,'supervisor',true);await expect(pb.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
  const tab=await a.newPage();await tab.goto('/cliente/');await expect(tab.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
  await pa.getByRole('button',{name:'Salir del cliente',exact:true}).click();await tab.reload();await expect(tab.getByRole('heading',{name:'Acceso a Consulta'})).toBeVisible();await pb.reload();await expect(pb.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
  await login(pa,'vendedor',true);await expect(pa.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
  const id=lab.resources.cliente;const [info]=JSON.parse(execFileSync('docker',['inspect',id],{encoding:'utf8'}));if(info.Config.Labels['axion.ampliacion.owner']!==lab.owner||info.Config.Labels['axion.ampliacion.source']!==lab.source.sha256)throw Error('Client restart ownership drift');
  execFileSync('docker',['restart',id],{stdio:'ignore',timeout:30000});
  await expect(async()=>{await pb.reload();await expect(pb.getByRole('heading',{name:'Acceso a Consulta'})).toBeVisible();}).toPass({timeout:30000});await login(pb,'supervisor',true);await expect(pb.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
 }finally{await a.close();await b.close();}
});

test('BrowserCertificateMismatchIsRejectedWithoutTlsBypass',async({browser})=>{
 const negative=lab.certificateNegative;expect(negative.loopbackPort).toBe(19443);
 let received=0;const server=https.createServer({key:fs.readFileSync(negative.keyHandle),cert:fs.readFileSync(negative.certHandle)},(_,response)=>{received++;response.end('owned-negative');});
 server.on('tlsClientError',(_,socket)=>socket.destroy());
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(negative.loopbackPort,'127.0.0.1',resolve);});
 const context=await browser.newContext({ignoreHTTPSErrors:false,storageState:{cookies:[],origins:[]}});
 try{
  const page=await context.newPage();let code='';try{await page.goto('https://localhost:'+negative.loopbackPort+'/');}catch(error){code=String(error.message).includes('ERR_CERT_COMMON_NAME_INVALID')?'ERR_CERT_COMMON_NAME_INVALID':'OTHER';}
  expect(code).toBe('ERR_CERT_COMMON_NAME_INVALID');expect(received).toBe(0);
  fs.writeFileSync(path.join(out,'browser-certificate-negative.json'),JSON.stringify({nativeId:test.info().title,code,httpRequests:received,validOwnCaChain:true,tlsBypass:false,loopbackPort:negative.loopbackPort},null,2),{mode:0o600});
 }finally{await context.close();await new Promise(resolve=>server.close(resolve));}
});

test('BrowserOriginRegression_TrustedTlsSameOriginAndStrictNegatives',async({browser})=>{
 const context=await browser.newContext({baseURL:lab.urls.erp,storageState:{cookies:[],origins:[]},ignoreHTTPSErrors:false});
 const observed=[];let responsePolicy;
 try{
  const page=await context.newPage();
  page.on('request',r=>{if(r.method()==='POST'&&new URL(r.url()).pathname==='/cliente/acceso')observed.push({method:'POST',path:'/cliente/acceso',origin:r.headers().origin??null});});
  const response=await page.goto('/cliente/acceso');responsePolicy=response.headers()['referrer-policy'];
  fs.writeFileSync(path.join(out,'origin-regression-BEFORE.json'),JSON.stringify({nativeId:test.info().title,policy:responsePolicy,strictTls:true,beforeFormSubmit:true},null,2),{mode:0o600});
  await login(page,'administrador',true);await expect(page.getByRole('heading',{name:'Catálogo de productos'})).toBeVisible();
  expect(responsePolicy).toBe('same-origin');expect(observed).toHaveLength(1);expect(observed[0].origin).toBe(new URL(lab.urls.erp).origin);
  const negatives=[];
  for(const origin of ['null','https://foreign.invalid',new URL(lab.urls.api).origin,new URL(lab.urls.erp).origin+', '+new URL(lab.urls.erp).origin]){
   await page.goto('/cliente/acceso');const csrfToken=await page.locator('form:has(#UserNameOrEmail) [name="__RequestVerificationToken"]').inputValue();
   const account=credentials.accounts.administrador;
   const r=await context.request.post('/cliente/acceso',{maxRedirects:0,headers:{Origin:origin},form:{UserNameOrEmail:account.userNameOrEmail,Password:account.password,__RequestVerificationToken:csrfToken}});negatives.push({origin,status:r.status(),validCsrf:true,ownedCredentials:true});expect(r.status()).toBe(400);
  }
  const csrf=await context.request.post('/cliente/acceso',{headers:{Origin:new URL(lab.urls.erp).origin},form:{UserNameOrEmail:'owned-invalid',Password:'owned-invalid'}});expect(csrf.status()).toBe(400);
  fs.writeFileSync(path.join(out,'origin-regression-GREEN.json'),JSON.stringify({nativeId:test.info().title,policy:responsePolicy,observed,negatives,missingCsrf:csrf.status(),trustedTls:true},null,2),{mode:0o600});
 }finally{await context.close();}
});

test('ClientRealAbsoluteExpiryOnlyKeepsFreshContextErpAndCurrentAuthority',async({browser})=>{
 test.setTimeout(95000); // Additive case only; every inherited timeout stays unchanged.
 if(lab.isolatedAbsoluteExpiry?.issuerMinutes!==1)throw Error('Separate real one-minute fixture required; no clock/token mutation');
 function states(){return Object.fromEntries(['api','cliente','postgres'].map(role=>{
  const result=execFileSync('docker',['inspect','--format','{{json .Id}}\n{{json .State.StartedAt}}\n{{json .State.Running}}\n{{json .RestartCount}}',lab.resources[role]],{encoding:'utf8'}).trim().split('\n').map(x=>JSON.parse(x));
  if(result[0]!==lab.resources[role]||result[2]!==true)throw Error('Expiry dependency identity or running state drift');return [role,result];
 }));}
 async function authority(context){
  const account=credentials.accounts.administrador;
  const auth=await context.request.post(lab.urls.api+'api/auth/login',{data:{userNameOrEmail:account.userNameOrEmail,password:account.password}});
  if(auth.status()!==200)throw Error('Current own account authentication failed');const token=(await auth.json()).accessToken;
  const me=await context.request.get(lab.urls.api+'api/auth/me',{headers:{Authorization:'Bearer '+token}});
  if(me.status()!==200)throw Error('Actual current authority unavailable');const value=await me.json();return {id:value.userId,roles:value.roles};
 }
 const a=await browser.newContext({baseURL:lab.urls.erp,storageState:{cookies:[],origins:[]},ignoreHTTPSErrors:false}),b=await browser.newContext({baseURL:lab.urls.erp,storageState:{cookies:[],origins:[]},ignoreHTTPSErrors:false});
 try{
  const initialStates=states(),initialAuthority=await authority(a),pa=await a.newPage();await login(pa,'administrador',true);await expect(pa.locator('[data-producto]').first()).toBeVisible();
  const tab=await a.newPage();await tab.goto('/cliente/');await expect(tab.locator('[data-producto]').first()).toBeVisible();
  const ticket=(await a.cookies()).find(c=>c.name==='AxionERP.Cliente.Auth');if(!ticket||ticket.expires*1000<=Date.now()||ticket.expires*1000>Date.now()+65000)throw Error('Actual server-issued short absolute expiry missing');
  const expires=ticket.expires*1000;checkpoint('real-expiry-before-wait',{expiresEpochMs:expires,nowEpochMs:Date.now(),configuredBeforeStart:true});
  await new Promise(resolve=>setTimeout(resolve,Math.max(0,expires-Date.now()-20000)));
  // Refresh ONLY the independent ERP session before A expires, never A's client ticket.
  const erp=await a.newPage();await login(erp);await erp.waitForURL(u=>u.pathname!=='/account/login');await erp.goto('/notificaciones');await expect(erp.locator('#notificaciones-title')).toBeVisible();
  const unchanged=(await a.cookies()).find(c=>c.name==='AxionERP.Cliente.Auth');if(!unchanged||unchanged.expires!==ticket.expires)throw Error('Independent ERP login changed the client expiry');
  const pb=await b.newPage();await login(pb,'supervisor',true);await expect(pb.locator('[data-producto]').first()).toBeVisible();
  await new Promise(resolve=>setTimeout(resolve,Math.max(0,expires-Date.now()+1200)));
  await pa.goto('/cliente/?codigo='+encodeURIComponent(lab.cases.productoCodigo));await expect(pa.getByRole('heading',{name:'Acceso a Consulta'})).toBeVisible();await expect(pa.locator('[data-producto]')).toHaveCount(0);
  expect(new URL(pa.url()).searchParams.get('returnUrl')).toBe('/cliente/?codigo='+encodeURIComponent(lab.cases.productoCodigo));
  await tab.reload();await expect(tab.getByRole('heading',{name:'Acceso a Consulta'})).toBeVisible();
  await pb.goto('/cliente/');await expect(pb.locator('[data-producto]').first()).toBeVisible();await erp.goto('/notificaciones');await expect(erp.locator('#notificaciones-title')).toBeVisible();
  const finalAuthority=await authority(a);expect(finalAuthority.id===initialAuthority.id&&JSON.stringify(finalAuthority.roles)===JSON.stringify(initialAuthority.roles)).toBe(true);expect(states()).toEqual(initialStates);
  fs.writeFileSync(path.join(out,'real-expiry-only.json'),JSON.stringify({nativeId:test.info().title,expiresEpochMs:expires,afterEpochMs:Date.now(),realWallClock:true,noFakeClock:true,issuerMinutes:1,configuredBeforeStart:true,noRoleOrActiveChange:true,currentAuthorityStillValid:true,independentFreshContextValid:true,erpSessionValid:true,expiredTabsRequireLogin:true,resourceStateBeforeAndAfter:initialStates,noDependencyRestartOrOutage:true},null,2),{mode:0o600});
 }finally{await a.close();await b.close();}
});
