/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
import {defineConfig} from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {validateLabMetadata} from './ampliacion/lab-guard.mjs';

// Fail closed before test discovery/navigation; no fallback to E2E_BASE_URL or the owner's demo.
const receiptPath=process.env.AXION_LAB_RECEIPT;
if(!receiptPath || !path.isAbsolute(receiptPath)) throw Error('AXION_LAB_RECEIPT private absolute path required (T4/T6 lab pending)');
const stat=fs.statSync(receiptPath);
if((stat.mode&0o077)!==0) throw Error('Private lab receipt required');
const lab=JSON.parse(fs.readFileSync(receiptPath,'utf8'));
const owner=process.env.AXION_LAB_OWNER,run=process.env.AXION_RUN_ID;
if(!/^t_[a-f0-9]{8}$/.test(owner||'') || !/^\d+$/.test(run||'') || lab.owner!==owner || String(lab.run)!==run || lab.scope!=='ampliacion-r1') throw Error('Wrong lab owner/run/scope');
if(process.env.DOCKER_CONTEXT!=='default'||process.env.DOCKER_CONFIG!=='/home/ray/.hermes/cache/scratch/docker-nocreds') throw Error('Explicit owned Docker context/config required');
const resources={};
for(const name of ['erp','api','gateway','postgres']) {
 const id=lab.resources?.[name];
 if(!/^[a-f0-9]{64}$/.test(id||'')) throw Error('Exact owned container IDs required');
 const [resource]=JSON.parse(execFileSync('docker',['inspect',id],{encoding:'utf8',maxBuffer:1024*1024}));
 resources[name]=resource;
}
validateLabMetadata({lab,owner,run,urls:{erp:process.env.AXION_ERP_URL,api:process.env.AXION_API_URL},resources});
if(!lab.source?.sha256 || !/^[a-f0-9]{64}$/.test(lab.source.sha256) || !lab.source.path || !path.isAbsolute(lab.source.path)) throw Error('Running source/build receipt required');
const {createHash}=await import('node:crypto');
if(createHash('sha256').update(fs.readFileSync(lab.source.path)).digest('hex')!==lab.source.sha256) throw Error('Source receipt drift');
const state=lab.browser?.storageState;
if(!state||!path.isAbsolute(state)||(fs.statSync(state).mode&0o077)!==0) throw Error('Private lab-only authenticated browser state required');
if(!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(lab.cases?.unreadEventId||'') || lab.cases.unreadEventId==='00000000-0000-0000-0000-000000000000' || typeof lab.cases?.invoiceNumero!=='string' || !lab.cases.invoiceNumero.trim()) throw Error('Actual owned seeded case identities required');
export default defineConfig({
 testDir:'./ampliacion',testMatch:['notificaciones.spec.mjs','cliente.spec.mjs','journey.spec.mjs','t6-review-regressions.spec.mjs'],fullyParallel:false,workers:1,retries:0,
 timeout:45000,outputDir:path.join(path.dirname(receiptPath),'T2-browser-results'),
 reporter:[['line'],['json',{outputFile:path.join(path.dirname(receiptPath),'T2-browser-report.json')}]],
 use:{baseURL:lab.urls.erp,storageState:state,ignoreHTTPSErrors:false,trace:'off',screenshot:'off',video:'off'},
 metadata:{owner,run,labReceipt:receiptPath,source:lab.source.sha256}
});
