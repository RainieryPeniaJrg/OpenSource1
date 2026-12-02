/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {validateLabMetadata} from './lab-guard.mjs';

// UNIT FIXTURE ONLY: all metadata below is explicitly synthetic, solely IN MEMORY.
// No container, receipt file, native admission, browser, TLS or deployment is created.
function unitFixture(erpPort='18443',apiPort='18444') {
 const owner='t_aaaaaaaa',run='1',source='e'.repeat(64);
 const lab={owner,run,scope:'ampliacion-r1',source:{sha256:source},urls:{erp:`https://localhost:${erpPort}/`,api:`https://localhost:${apiPort}/`},resources:{}};
 const resources={};
 for(const [index,name] of ['erp','api','gateway','postgres'].entries()) {
  const id=String(index+1).repeat(64);lab.resources[name]=id;
  resources[name]={Id:id,State:{Running:true},Config:{Labels:{'axion.ampliacion.owner':owner,'axion.ampliacion.run':run,'axion.ampliacion.source':source}}};
 }
 // Hypothetical inspect keys only, NOT an internal API port contract for T4.
 resources.gateway.NetworkSettings={Ports:{'443/tcp':[{HostIp:'127.0.0.1',HostPort:erpPort}],'8443/tcp':[{HostIp:'127.0.0.1',HostPort:apiPort}]}};
 return {lab,owner,run,urls:{...lab.urls},resources};
}
for(const [name,erp,api] of [['PlannedLocalhostOrigins','18443','18444'],['RestoreLocalhostOrigins','19443','19444'],['ExplicitAlternativePair','20443','20444']]) {
 test(`UnitMetadata_${name}_accepts_independent_owned_bindings`,()=>assert.doesNotThrow(()=>validateLabMetadata(unitFixture(erp,api))));
}
test('UnitMetadata_no_assumed_internal_API_port',()=>{
 const f=unitFixture(),ports=f.resources.gateway.NetworkSettings.Ports;
 ports['443/tcp'].push(...ports['8443/tcp']);delete ports['8443/tcp'];
 assert.doesNotThrow(()=>validateLabMetadata(f));
});
const invalidMetadata=[
 ['absent_receipt',f=>{f.lab=undefined;},/owner\/run\/scope/],
 ['foreign_receipt_owner',f=>{f.lab.owner='t_bbbbbbbb';},/owner\/run\/scope/],
 ['foreign_receipt_run',f=>{f.lab.run='2';},/owner\/run\/scope/],
 ['foreign_scope',f=>{f.lab.scope='other';},/owner\/run\/scope/],
 ['malformed_owner',f=>{f.owner=f.lab.owner='owner';},/owner\/run\/scope/],
 ['malformed_run',f=>{f.run=f.lab.run='run';},/owner\/run\/scope/],
 ['absent_source',f=>{delete f.lab.source;},/source\/build/],
 ['invalid_source',f=>{f.lab.source.sha256='invalid';},/source\/build/],
 ['missing_gateway_bindings',f=>{delete f.resources.gateway.NetworkSettings;},/not bound/],
 ['wrong_ERP_host_port',f=>{f.resources.gateway.NetworkSettings.Ports['443/tcp'][0].HostPort='18445';},/not bound/],
 ['wrong_API_host_port',f=>{f.resources.gateway.NetworkSettings.Ports['8443/tcp'][0].HostPort='18445';},/not bound/],
 ['public_binding',f=>{f.resources.gateway.NetworkSettings.Ports['443/tcp'][0].HostIp='0.0.0.0';},/only exact loopback/],
 ['public_binding_alongside_loopback',f=>{f.resources.gateway.NetworkSettings.Ports['443/tcp'].push({HostIp:'0.0.0.0',HostPort:'28443'});},/only exact loopback/],
 ['IPv6_wildcard',f=>{f.resources.gateway.NetworkSettings.Ports['8443/tcp'][0].HostIp='::';},/only exact loopback/],
 ['duplicate_host_mapping',f=>{f.resources.gateway.NetworkSettings.Ports['443/tcp'].push({HostIp:'127.0.0.1',HostPort:'18443'});},/not bound exactly/],
 ['same_endpoint',f=>{f.urls.api=f.lab.urls.api=f.lab.urls.erp;},/must be distinct/],
 ['configured_URL_mismatch',f=>{f.urls.api='https://localhost:19444/';},/receipt-bound/],
 ['missing_configured_URL',f=>{delete f.urls.erp;},/receipt-bound/],
 ['duplicate_resource_ID',f=>{f.lab.resources.api=f.lab.resources.erp;f.resources.api=f.resources.erp;},/distinct owned/],
];
for(const name of ['erp','api','gateway','postgres']) {
 invalidMetadata.push([`${name}_stopped`,f=>{f.resources[name].State.Running=false;},/foreign or stopped/]);
 invalidMetadata.push([`${name}_foreign_owner`,f=>{f.resources[name].Config.Labels['axion.ampliacion.owner']='t_bbbbbbbb';},/foreign or stopped/]);
 invalidMetadata.push([`${name}_foreign_run`,f=>{f.resources[name].Config.Labels['axion.ampliacion.run']='2';},/foreign or stopped/]);
 invalidMetadata.push([`${name}_wrong_exact_ID`,f=>{f.resources[name].Id='f'.repeat(64);},/foreign or stopped/]);
 if(name!=='postgres')invalidMetadata.push([`${name}_foreign_source`,f=>{f.resources[name].Config.Labels['axion.ampliacion.source']='f'.repeat(64);},/artifact\/source/]);
}
for(const [name,mutate,error] of invalidMetadata) test(`UnitMetadata_rejects_${name}`,()=>{
 const f=unitFixture();mutate(f);assert.throws(()=>validateLabMetadata(f),error);
});
const invalidOrigins=[
 ['foreign_host','https://foreign.invalid:18443/'],['IP_not_approved_localhost','https://127.0.0.1:18443/'],
 ['HTTP','http://localhost:18443/'],['userinfo','https://user@localhost:18443/'],
 ['query','https://localhost:18443/?x=1'],['empty_query','https://localhost:18443/?'],
 ['fragment','https://localhost:18443/#x'],['empty_fragment','https://localhost:18443/#'],
 ['nonroot','https://localhost:18443/cliente/'],['normalized_nonroot','https://localhost:18443/a/../'],
 ['missing_root_slash','https://localhost:18443'],['wrong_port','https://localhost:18445/'],['malformed','not-a-URL']
];
for(const [name,url] of invalidOrigins) test(`UnitMetadata_rejects_origin_${name}`,()=>{
 const f=unitFixture();f.lab.urls.erp=f.urls.erp=url;assert.throws(()=>validateLabMetadata(f));
});
test('ActualConfig_absent_receipt_fails_closed_before_discovery_no_browser',()=>{
 const env={...process.env};delete env.AXION_LAB_RECEIPT;
 const result=spawnSync(process.execPath,['--input-type=module','-e',"await import('./playwright.ampliacion.config.mjs')"],{cwd:new URL('..',import.meta.url),env,encoding:'utf8',timeout:10000});
 assert.equal(result.status,1);
 assert.ok(result.stderr.includes('AXION_LAB_RECEIPT private absolute path required (T4/T6 lab pending)'));
 assert.ok(!result.stderr.includes('Cannot find package'));
});
