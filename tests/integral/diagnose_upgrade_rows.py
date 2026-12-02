import hashlib,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import ROOT,BASE,DATA,Lab,runtime,psycopg,q,wait
from parte3.config import load,instance_dir
out=max(BASE.glob('ug-*-cold-upgrade'),key=lambda p:p.stat().st_mtime);tag=out.name.removesuffix('-cold-upgrade');original=json.loads((out/'private-backup/original-config.json').read_text());pe=dict(x.split('=',1) for x in original[0]['Config']['Env']);base=json.loads((out/'baseline-data.json').read_text());c=load(DATA,tag);l=Lab(tag);l.c=c;l.root=instance_dir(DATA,tag)
cold=json.loads(runtime.docker(['inspect',tag+'-cold-pg']).stdout)[0];assert cold['Config']['Labels']['axion.parte3.owner']==tag
try:
    runtime.docker(['start',cold['Id']]);runtime.compose(c,DATA,['start','--wait','postgres']);l.refresh()
    cold=json.loads(runtime.docker(['inspect',cold['Id']]).stdout)[0];ip=next(iter(cold['NetworkSettings']['Networks'].values()))['IPAddress']
    time.sleep(1)
    report=[]
    for old,new in zip(base,('axion_app','axion_identity')):
        with psycopg.connect(host=ip,dbname=old,user=pe['POSTGRES_USER'],password=pe['POSTGRES_PASSWORD'],autocommit=True) as a,l.connect(db=new) as b:
            for table in base[old]:
                query=q.SQL('SELECT to_jsonb(t)::text FROM {} t').format(q.Identifier(table))
                ra=sorted(x[0] for x in a.execute(query));rb=sorted(x[0] for x in b.execute(query))
                if ra!=rb:
                    ma=[json.loads(x) for x in ra];mb=[json.loads(x) for x in rb]
                    fields=sorted({key for x in ma for y in mb if x.get('Id')==y.get('Id') for key in x if x.get(key)!=y.get(key)})
                    report.append({'database':old,'table':table,'different_fields':fields,'a_count':len(ra),'b_count':len(rb)})
    (out/'row-comparison.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
finally:runtime.docker(['stop',cold['Id']]);runtime.compose(c,DATA,['stop','postgres'])
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
