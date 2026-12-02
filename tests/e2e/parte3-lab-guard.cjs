/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
// Pure attestation checks; the config obtains every Docker field from the exact container ID.
function validService({service, phase, run, id, url, lab, labels, state, ports, bindings}) {
  if (lab.run_id !== run || !/^[a-f0-9]{64}$/.test(id)
      || labels['axion-parte3.run'] !== run || labels['axion-parte3.scope'] !== 'baseline-e2e') return false;
  const target = new URL(url);
  if (target.protocol !== 'http:' || target.hostname !== '127.0.0.1') return false;
  if (state.Running)
    return ports['8080/tcp']?.some(p => p.HostIp === '127.0.0.1' && p.HostPort === target.port) === true;
  return service === 'api' && phase === 'api-down' && state.Status === 'exited'
    && lab.api_down?.id === id && lab.api_down?.url === url
    && bindings['8080/tcp']?.every(p => p.HostIp === '127.0.0.1' && (p.HostPort === '' || p.HostPort === target.port)) === true
    && bindings['8080/tcp'].length === 1;
}
module.exports = {validService};
