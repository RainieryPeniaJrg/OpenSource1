/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
// Pure metadata checks only. The config still obtains private files and fresh docker inspect
// itself. Calling this function does not admit a browser, verify TLS, or provision a lab.
export function validateLabMetadata({lab,owner,run,urls,resources}) {
 if(!lab || !/^t_[a-f0-9]{8}$/.test(owner||'') || !/^\d+$/.test(run||'') || lab.owner!==owner || String(lab.run)!==run || lab.scope!=='ampliacion-r1') throw Error('Wrong lab owner/run/scope');
 if(!/^[a-f0-9]{64}$/.test(lab.source?.sha256||'')) throw Error('Running source/build receipt required');
 const ids=new Set();
 for(const name of ['erp','api','gateway','postgres']) {
  const id=lab.resources?.[name],resource=resources?.[name];
  if(!/^[a-f0-9]{64}$/.test(id||'') || ids.has(id)) throw Error('Exact distinct owned container IDs required');
  ids.add(id);
  if(resource?.Id!==id || resource.State?.Running!==true || resource.Config?.Labels?.['axion.ampliacion.owner']!==owner || resource.Config?.Labels?.['axion.ampliacion.run']!==run) throw Error('Lab resource is foreign or stopped');
  if(name!=='postgres' && resource.Config.Labels['axion.ampliacion.source']!==lab.source.sha256) throw Error('Running artifact/source binding mismatch');
 }
 // Inspect every actual published binding, never assume either endpoint's container port.
 const bindings=Object.values(resources.gateway.NetworkSettings?.Ports||{}).flatMap(value=>value||[]);
 if(bindings.some(binding=>binding.HostIp!=='127.0.0.1')) throw Error('Gateway must publish only exact loopback bindings');
 const origins=new Set();
 for(const key of ['erp','api']) {
  const raw=lab.urls?.[key];
  let url;try {url=new URL(raw);}catch {throw Error('Explicit receipt-bound HTTPS localhost root URLs required');}
  if(url.protocol!=='https:' || url.hostname!=='localhost' || url.username || url.password || url.pathname!=='/' || url.search || url.hash || raw!==url.origin+'/' || urls?.[key]!==raw) throw Error('Explicit receipt-bound HTTPS localhost root URLs required');
  if(origins.has(url.origin)) throw Error('ERP and API endpoints must be distinct');
  origins.add(url.origin);
  if(bindings.filter(binding=>binding.HostIp==='127.0.0.1' && binding.HostPort===(url.port||'443')).length!==1) throw Error('HTTPS URL not bound exactly to owned gateway');
 }
}
