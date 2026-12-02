import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lab import Lab,runtime,DATA,q
from parte3.config import load,instance_dir
BASE=Path(__file__).resolve().parents[2]/'.local/parte3/recovery-20261117'
d=max(BASE.glob('ug-*-cold-upgrade'),key=lambda p:p.stat().st_mtime);tag=d.name.removesuffix('-cold-upgrade');c=load(DATA,tag);l=Lab(tag);l.c=c;l.root=instance_dir(DATA,tag)
try:
    runtime.compose(c,DATA,['start','--wait','postgres']);l.refresh();base=json.loads((d/'baseline-data.json').read_text());dif=[]
    for old,new in zip(base,('axion_app','axion_identity')):
        with l.connect(db=new) as conn:
            for table,e in base[old].items():
                cols=q.SQL(',').join(q.Identifier(x) for x in e['columns'])
                txt=conn.execute(q.SQL("SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text)::text,'[]') FROM (SELECT {} FROM {}) t").format(cols,q.Identifier(table))).fetchone()[0]
                h=hashlib.sha256(txt.encode()).hexdigest()
                if h!=e['sha256']:dif.append({'db':old,'table':table,'oldcount':e['count'],'newcount':len(json.loads(txt)),'oldhash':e['sha256'],'newhash':h})
    (d/'restore-differences.json').write_text(json.dumps(dif,indent=2));print(json.dumps(dif,indent=2))
finally:runtime.compose(c,DATA,['stop','postgres'])
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
