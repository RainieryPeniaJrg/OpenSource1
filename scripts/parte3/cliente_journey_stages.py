"""Public catalogue stages use their own base lab, never a demo receipt with dummy sale IDs."""
import json
import os
from pathlib import Path
from .config import ConfigError
from . import runtime

CASE = 'T6_F6_06_EmptyCatalogueBeforeProductSeedAndSeededControl'


def catalogue_pair(rows):
    ids = []
    if len(rows) != 2:
        raise ConfigError('Both catalogue stages required')
    for total, row in enumerate(rows):
        cases = row['native']
        if (row['stage'] != ('empty', 'seeded')[total] or row['sqlTotal'] != total or row['apiTotal'] != total
                or row['command']['exit'] != 0 or len(cases) != 1 or cases[0]['name'] != CASE
                or cases[0]['nativeResults'] != [{'status': 'passed', 'retry': 0}]):
            raise ConfigError('Catalogue native phase or observed totals rejected')
        ids.append(cases[0]['id'])
    if not ids[0] or ids[0] != ids[1]:
        raise ConfigError('Catalogue phases must have the same native identity')
    return ids[0]


def browser_env(lab, out, receipt, **extra):
    home = lab['browserHome']
    return {**os.environ, 'AXION_RUN_ID': lab['runId'], 'AXION_LAB_RECEIPT': str(out/'browser-lab.json'),
            'AXION_LAB_CREDENTIALS_FILE': receipt['credentialsHandle'], 'AXION_ERP_URL': receipt['urls']['erp'],
            'AXION_JOURNEY_DIR': str(out), 'NODE_EXTRA_CA_CERTS': lab['tls']['tlsCaFile'], 'HOME': home,
            'XDG_CONFIG_HOME': str(Path(home)/'.config'), 'PLAYWRIGHT_BROWSERS_PATH': '/home/ray/.cache/ms-playwright', **extra}


def run_catalogue(fixture, native_browser_cases):
    """Different config contract: no seeded-sale storage state exists in this base lab."""
    f = fixture
    f.start(profile='base')
    origin = f.c['ingress']['webOrigin']
    handle = f.out/'credentials.json'
    runtime.write_json(handle, {'owner': f.lab['owner'], 'run': f.lab['runId'], 'source': f.lab['sourceManifest']['sha256'],
        'clienteId': f.resources['cliente'], 'accounts': {'administrador': {'password': f.c['secrets']['seed'], 'userNameOrEmail': 'admin'}}})
    result = []
    for stage, want in (('empty', 0), ('seeded', 1)):
        d = f.out/stage
        d.mkdir(mode=0o700)
        r = {'owner': f.lab['owner'], 'run': f.lab['runId'], 'source': f.lab['sourceManifest'], 'urls': {'erp': origin},
             'resources': {'cliente': f.resources['cliente']}, 'credentialsHandle': str(handle)}
        runtime.write_json(d/'browser-lab.json', r)
        api = f.api('/api/productos?tamanoPagina=20')['total']
        sql = int(f.sql('SELECT count(*) FROM "Productos";'))
        if api != want or sql != want:
            raise ConfigError('Catalogue SQL/API stage not established')
        raw = d/'native.json'
        config = d/'catalogue.config.mjs'
        config.write_text('export default '+json.dumps({'testDir': str(runtime.ROOT/'tests/e2e/ampliacion'),
            'testMatch': 't6-review-regressions.spec.mjs', 'workers': 1, 'timeout': 45000, 'retries': 0,
            'reporter': [['json', {'outputFile': str(raw)}]], 'outputDir': str(d/'browser-results'),
            'use': {'baseURL': origin, 'ignoreHTTPSErrors': False, 'trace': 'off', 'screenshot': 'off', 'video': 'off'}}))
        command = f.command(['npx','--no-install','playwright','test','--config',str(config),'--grep', '^.* '+CASE+'$'],
                            runtime.ROOT/'tests/e2e', env=browser_env(f.lab,d,r,AXION_REVIEW_CATALOGUE=stage), timeout=90)
        cases = native_browser_cases(json.loads(raw.read_text())) if raw.exists() else []
        row = {'stage': stage,'command': command,'native': cases,'sqlTotal': sql,'apiTotal': api,'raw': str(raw)}
        runtime.write_json(d/'result.json',row)
        result.append(row)
        if command['exit'] or len(cases)!=1 or cases[0]['name']!=CASE or cases[0]['nativeResults']!=[{'status':'passed','retry':0}]:
            raise ConfigError('Catalogue native stage failed')
        if stage == 'empty':
            f.api('/api/productos', {'codigo': 'T6-BASE-CONTROL','nombre': 'Producto de control','precioVenta': 1}, expected=201)
    return {'nativeId': catalogue_pair(result),'executions': result}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
