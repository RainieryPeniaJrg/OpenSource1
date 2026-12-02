"""Read-only regression composition. Caller supplies a trusted, external index pin.

Hashes bind custody, not the truth of arbitrary producer assertions. Native
outputs are parsed again and legacy evidence is retained at its own epoch.
"""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from collections import Counter
from .config import ConfigError
from .receipts import read_trx
from .runtime_v2 import _owned
from .cliente_regression_applicability import compare_inputs, EXCLUDED

APPLICABILITY_KINDS = frozenset({
    'FINAL-manifest.json', 'FINAL.json', 'effective-current.json', 'exit',
    'public-journey.json', 'browser-native-expected.json', 'T2-browser-report.json',
    'result.json', 'native.json', 'native-unittest-private.log', 'node.exit', 'node.log',
    'binding-reuse.json',
    'before.json', 'after.json', 'discovery.json', 'execution.json',
})


def require(ok, reason):
    if not ok:
        raise ConfigError(reason)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identities(rows):
    keys = {(r['id'], r['name']) for r in rows}
    require(len(keys) == len(rows), 'Duplicate native identity')
    return keys


def native_trx(path):
    payload = path.read_bytes()
    require(b'\x00' not in payload and b'<!' not in payload,'Unsupported TRX declaration')
    root = ET.fromstring(payload)
    diagnostic = root.find('./{*}ResultSummary/{*}Counters')
    rows = read_trx(path)
    require(diagnostic is not None and bool(rows), 'Missing native results/counters')
    for key in ('total', 'executed', 'passed'):
        require(int(diagnostic.attrib[key]) == len(rows), 'Native counters disagree')
    require(all(int(v)==0 for k,v in diagnostic.attrib.items() if k not in ('total','executed','passed')), 'Non-passing native counters')
    require(all(r['outcome']=='Passed' and re.fullmatch(r'[a-fA-F0-9-]{36}',r['id']) for r in rows),'Non-passing or malformed native result')
    identities(rows)
    return rows


class Evidence:
    def __init__(self, root):
        self.root = root
        self.base = root/'.local/parte3/ampliacion-r1'
        self.sealed = {}

    def artifact(self, ref, *, sealed=False):
        p = Path(ref['path'])
        require(p.is_absolute() and '..' not in p.parts and p.is_relative_to(self.base), 'Foreign evidence path')
        require(re.fullmatch('[a-f0-9]{64}',ref['sha256']) is not None, 'Invalid evidence digest')
        # No general filesystem reader: only exact known non-secret artifact names.
        require(p.name in APPLICABILITY_KINDS or p.name in {'evidence.json','final-seals.json','verified-evidence.json','final-native.json','BEFORE.json','partition-plan.json','full-discovery.exit.json','native-exit.json','selection.json','selection.exit.json','lifecycle.json','results.json','native.trx','expected-native-methods.json','native-unittest.json','native-unittest.log','native-dotnet-identities.json','journey-receipt.json','binding2.json','discovery.log','native.log','build.log','native.exit','build.exit','discovery.exit','clr-proof.json','source.json'} or re.fullmatch(r'c2-source-\d+\.json',p.name), 'Unadmitted evidence artifact kind')
        if sealed:
            require(self.sealed.get(str(p)) == ref['sha256'], 'Evidence not in authenticated seal')
        return self.checked(p, ref)

    @staticmethod
    def checked(p, ref):
        p=_owned(p)
        require(p.stat().st_size < 64*1024*1024 and ('bytes' not in ref or p.stat().st_size == ref['bytes']), 'Evidence size mismatch')
        require(digest(p)==ref['sha256'], 'Evidence digest mismatch')
        return p

    def seal(self, ref):
        seal=json.loads(self.artifact(ref).read_text())
        for rows in (seal[key] for key in ('outputs','support','runtime')):
            for row in rows:
                require(self.sealed.setdefault(row['path'],row['sha256'])==row['sha256'],'Conflicting seals')

    def json(self, ref, sealed=False):
        return json.loads(self.artifact(ref,sealed=sealed).read_text())

    def sibling(self, folder, name):
        p=str(folder/name)
        return self.artifact({'path':p,'sha256':self.sealed[p]},sealed=True)


def require_selection(actual, expected):
    require(Counter(actual)==Counter(expected),'Native selection does not reconcile')


def compose(root, index_path, pin):
    from .installation_provenance_v2 import input_paths_v2
    from .cliente_regression_applicability import applicability, safe_file
    e = Evidence(root)
    try:
        index=e.json({'path':str(index_path),'sha256':pin})
        require(set(index)=={'schema','c2','c5','seals','current','applicability'},'Wrong evidence index type')
        require(index['schema']=='t6-regression-v4','Wrong evidence schema')
        require(set(index['current'])=={'source','clr','clrSource'},'Wrong current evidence layers')
        for ref in index['seals']:e.seal(ref)
        c2=e.json(index['c2'],True)['retainedC2']; c5=e.json(index['c5'],True)
        full=e.json(index['current']['source']); baseline=full['files']; required=input_paths_v2(root)
        require(not set(required)&EXCLUDED and set(required)==set(baseline) and all(digest(safe_file(root,k))==v['sha256'] for k,v in baseline.items()),'Stale or incomplete current source')
        original=json.loads((root/'.superpowers/sdd/2026-11-12-parte3-implementacion-integral/original-cases.json').read_text())
        components={}
        for role,count in [('Smoke',2093),('Ampliacion',241)]:
            entries=c2['nativeDotNet']['OpenSource1.'+role+'Tests']; rows=[]
            for group in entries:
                require(group['exit']==0 and group['nativeCommand'],'Missing successful native execution')
                assembly=Path(group['dll']['path']); require(assembly.is_relative_to(root/'tests') and assembly.name=='OpenSource1.'+role+'Tests.dll','Wrong native binary identity')
                require(group['nativeCommand'][:3]==['/home/ray/.dotnet/dotnet','vstest',str(assembly)],'Wrong retained native command')
                native=native_trx(e.artifact(group['trx'],sealed=True)); require(native==group['cases'],'TRX differs from sealed cases'); rows.extend(native)
            keys=identities(rows); require(len(keys)==count,'Incomplete retained native coverage')
            if role=='Smoke':require(keys==identities(original),'Original exact native identities differ')
            components[role]={'mode':'RETAINED_HISTORICAL','cases':rows,'groups':len(entries)}
        all_parts=[]; names=[]; plan=None
        require(len(c5['groups'])==70,'Missing Parte3 partitions')
        for i,group in enumerate(c5['groups']):
            p=e.artifact(group['resultRef'],sealed=True); folder=p.parent
            if plan is None:
                plan=json.loads(e.sibling(folder.parent,'partition-plan.json').read_text())
                require(json.loads(e.sibling(folder.parent,'full-discovery.exit.json').read_text())['exit']==0
                        and len(plan['groups'])==70,'Incomplete C5 discovery')
            state=e.json(group['exitRef'],True); life=e.json(group['lifecycleRef'],True)
            require(group['index']==i and state['exit']==0 and not life['errors'] and not life['unpairedCandidateVolumes'],'Parte3 failed or lifecycle evidence missing')
            require(set(life['containers'])==set(life['containerReadback'])==set(life['destroyContainerNs']) and set(life['volumes'])==set(life['volumeReadback'])==set(life['destroyVolumeNs']),'Orphaned Parte3 lifecycle')
            raw=e.sibling(folder,'native.trx'); actual=native_trx(raw); check=json.loads(p.read_text())
            require(actual==[{k:r[k] for k in ('id','name','outcome')} for r in check['cases']] and check['cases']==group['cases'] and digest(raw)==check['trxSha256'] and not check['errors'],'Parte3 native record mismatch')
            selection=json.loads(e.sibling(folder,'selection.json').read_text()); require(selection['match'] is True,'Missing partition selection')
            planned=plan['groups'][i]
            require(planned['index']==i and group['source']==planned['source'] and group['methodFilter']==planned['filter'], 'C5 partition source or filter differs')
            require_selection(selection['names'],planned['expected'])
            require_selection([x['name'] for x in actual],selection['names']); names.extend(selection['names']); all_parts.extend(actual)
        require(len(identities(all_parts))==132 and len(set(names))==132,'Incomplete or overlapping Parte3 selection')
        require_selection(names,plan['expected']); components['Parte3']={'mode':'RETAINED_HISTORICAL','cases':all_parts,'groups':70}
        expected, report, raw=c2['bootstrap']; expected=e.json(expected,True); report=e.json(report,True); log=e.artifact(raw,sealed=True).read_text()
        methods=report['methods']; events=report['subtestEvents']; require(len(methods)==report['nativeTestsRun']==231 and len(events)==249 and 'Ran 231 tests' in log and log.rstrip().endswith('OK'),'Bootstrap native methods or subtests missing')
        require_selection([x['id'] for x in methods],expected); require(all(x['outcome']=='Passed' for x in methods+events) and not any(report[x] for x in ('failures','errors','skips','missing','duplicates')),'Nonpassing Bootstrap evidence')
        components['Bootstrap']={'mode':'RETAINED_HISTORICAL','methods':methods,'subtests':events}
        curr=index['current']; proof=e.json(curr['clr'],True); current_rows=native_trx(e.artifact(proof['trx'],sealed=True)); require(identities(current_rows)==identities(components['Ampliacion']['cases']),'Current CLR exact native identities differ')
        require(all(e.artifact(proof[k],sealed=True).read_text().strip()=='0' for k in ('buildExit','discoveryExit','nativeExit')),'Current CLR execution failed')
        require(proof['sourceSha256']==curr['clrSource']['sha256'] and e.json(curr['clrSource'],True)['files'],'Wrong CLR epoch')
        discovery=e.artifact(proof['discovery'],sealed=True).read_text().split('The following Tests are available:',1)[1].splitlines()
        require_selection([x.strip() for x in discovery if x.startswith('    ')],[x['name'] for x in current_rows]); components['AmpliacionCurrent']={'mode':'EXECUTED_SEPARATELY','cases':current_rows,'producer':curr['clr']}
        prior_maps=[e.json(ref,True)['files'] for ref in c2['sourceMaps']];
        differences=sorted({k for m in prior_maps for k,v in m.items() if k not in baseline or baseline[k]['sha256']!=v['sha256']})
        matrix,pending=applicability(root,e,index,baseline,components,c2,c5,plan,proof)
        return {'phase':'regression','status':'REQUIRED_COVERAGE_PENDING' if pending else 'ALL_REQUIRED_COVERAGE_APPLICABLE',
                'components':components,'applicability':matrix,'requiredPending':pending,'currentSource':curr['source'],
                'legacyInputDifferences':differences,'freshNativeInvocation':False,'acceptance':'NOT_SELF_ACCEPTED'}
    except (KeyError,ValueError,TypeError,OSError,IndexError,ET.ParseError) as error:
        raise ConfigError('Regression evidence admission rejected ('+type(error).__name__+')') from None
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
