"""Binding2 is an execution epoch, not a reinterpretation of binding1."""
import hashlib,json
from pathlib import Path
from .config import ConfigError
from .release_v2 import ROLES,ID,HEX,context_files_v2

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def input_paths_v2(root):
    fixed=['scripts/parte3/backup_v2.py','tests/bootstrap/test_cliente_backup_v2.py','tests/bootstrap/install/test_cliente_runtime_v2.py','scripts/parte3_cliente_campaign.py','scripts/axion.py','scripts/parte3_cliente_release.py','Dockerfile.cliente','docker-compose.parte3.cliente.yml','deploy/parte3/Caddyfile.cliente.local.template','deploy/parte3/Caddyfile.cliente.tailnet.template','src/OpenSource1.Application/Security/LocalHttpsIngress.cs','src/OpenSource1.Api/Program.cs','src/OpenSource1.Blazor/Program.cs','tests/bootstrap/test_cliente_release_v2.py','tests/bootstrap/test_cliente_ingress_v2.py','tests/bootstrap/test_cliente_runtime_v2_fix_r1.py','tests/bootstrap/test_cliente_runtime_v2_umask_r2.py','tests/OpenSource1.AmpliacionTests/ClienteIngressTests.cs']
    fixed += ['tests/integral/test_cliente_notificaciones_journey.py','tests/e2e/ampliacion/journey.spec.mjs','tests/OpenSource1.AmpliacionTests/NotificationReplayTests.cs','tests/bootstrap/test_cliente_journey_admission.py','tests/e2e/playwright.ampliacion.config.mjs']
    fixed += ['tests/OpenSource1.AmpliacionTests/ClienteBrowserOriginRegressionTests.cs','tests/OpenSource1.AmpliacionTests/RealJwtNotificacionesRegressionTests.cs']
    fixed += ['tests/OpenSource1.AmpliacionTests/ClienteCatalogBindingRegressionTests.cs','tests/OpenSource1.AmpliacionTests/ErpLogoutReadFormsRegressionTests.cs']
    fixed += ['scripts/parte3/cliente_replay_observer.py','tests/bootstrap/test_cliente_replay_observer.py']
    fixed += ['scripts/parte3/cliente_journey_stages.py','tests/bootstrap/test_cliente_journey_stages.py']
    fixed += ['scripts/parte3/cliente_regression_evidence.py','tests/bootstrap/test_cliente_regression_evidence.py']
    fixed += ['tests/e2e/ampliacion/t6-review-regressions.spec.mjs','tests/e2e/ampliacion/notificaciones-state-transitions.test.mjs','tests/bootstrap/test_cliente_binding_membership_r2.py']
    return sorted(set(fixed)|{str(p.relative_to(root)) for p in context_files_v2(root)}|{'scripts/parte3/'+p for p in ['config_v2.py','release_v2.py','runtime_v2.py','ingress_v2.py','installation_provenance_v2.py','config.py','runtime.py','release.py','installation_provenance.py','tailnet.py','backup.py']})

def capture_binding_v2(source,root,selection):
    try:
        root=Path(root);records=json.loads(Path(source['path']).read_text())['files'];paths=input_paths_v2(root)
        if sha(source['path'])!=source['sha256']:raise ValueError()
        inputs={p:sha(root/p) for p in paths}
        if any(records[p]['sha256']!=h for p,h in inputs.items()):raise ValueError()
        if set(selection['imageIds'])!=set(ROLES) or type(selection['enabled']) is not bool:raise ValueError()
        if any(not ID.fullmatch(v) for v in selection['imageIds'].values()):raise ValueError()
        active=set(ROLES)-({'cliente'} if not selection['enabled'] else set())
        if set(selection['activeRoles'])!=active or len(selection['activeRoles'])!=len(active):raise ValueError()
        for k in ('lockSha256','configSha256','activationSha256'):
            if not HEX.fullmatch(selection[k]):raise ValueError()
        return {'schemaVersion':2,'sourceManifest':dict(source),'inputs':inputs,'selection':json.loads(json.dumps(selection))}
    except (KeyError,ValueError,TypeError,OSError):raise ConfigError('Binding2 capture rejected: exact execution inputs/selection required.') from None

def verify_reuse_v2(prior,root,selection):
    try:
        if prior['schemaVersion']!=2:raise ValueError()
        actual=capture_binding_v2(prior['sourceManifest'],root,selection)
        if actual!=prior:raise ValueError()
        return prior
    except (KeyError,ValueError,TypeError,OSError,ConfigError):raise ConfigError('Binding2 reuse rejected; new actual execution required, never rewrite prior receipts.') from None
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
