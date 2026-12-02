"""Execute the delivered Postman request definitions only in a NEW owned lab.
No arbitrary target URL, password argv or exported authentication response.
"""
import hashlib,json,re,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tests/integral'),str(ROOT/'scripts')]
from lab import Lab,http

def main():
 l=Lab().start()
 try:
  l.masters()
  v={'baseUrl':'','username':'admin','password':l.c['secrets']['seed'],'token':'','executorToken':'',
   'clienteId':l.client['id'],'productoId':l.product['id'],'facturaId':'', 'idempotencyKey':'t17-'+str(time.time_ns()),
   'missingId':'00000000-0000-0000-0000-000000000001'}
  col=ROOT/'docs/entregable-parte-3/api.postman_collection.json'
  results=[];private=[];sale=None;first=None
  for item in json.loads(col.read_text())['item']:
   req=item['request']
   def expand(s):return re.sub(r'\{\{(\w+)\}\}',lambda m:str(v[m[1]]),s)
   path=expand(req['url']);headers={h['key']:expand(h['value']) for h in req.get('header',[])}
   body=expand(req['body']['raw']) if 'body' in req else None
   auth=req.get('auth',{'type':'bearer','bearer':[{'key':'token','value':'{{token}}'}]})
   token=None if auth['type']=='noauth' else expand(auth['bearer'][0]['value'])
   expected=int(re.search(r'to.have.status\((\d+)\)', '\n'.join(item['event'][0]['script']['exec']))[1])
   s,b,h=http(l.c['api_port'],req['method'],path,body,token,headers)
   assert s==expected,(item['name'],s,expected)
   if item['name']=='Login admin':v['token']=json.loads(b)['accessToken']
   elif item['name']=='Login ejecutor':v['executorToken']=json.loads(b)['accessToken']
   elif item['name']=='Venta completa':
    sale=json.loads(b);v['facturaId']=sale['facturaId'];first=(s,b,h.get('Location') or h.get('location'))
   elif item['name']=='Replay exacto':assert first==(s,b,h.get('Location') or h.get('location'))
   row={'name':item['name'],'method':req['method'],'path':path,'expected':expected,'actual':s}
   # Authentication responses are deliberately NOT persisted, even privately.
   if not path.startswith('/api/auth/'):
    private.append({**row,'body':b.decode(),'headers':{k:v for k,v in h.items() if k.lower() in ['location','content-type']}})
    row['bodySha256']=hashlib.sha256(b).hexdigest()
   results.append(row)
  assert sale is not None
  l.wait_effect(sale['eventoId'])
  assert l.scalar('SELECT count(*) FROM "IntegrationOutbox" WHERE "Id"=%s',(sale['eventoId'],))==1
  assert l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(sale['eventoId'],))==1
  raw=l.out/'collection-wire.json';raw.write_text(json.dumps(private,indent=2))
  receipt={'ownedLab':True,'instance':l.instance,'collectionSha256':hashlib.sha256(col.read_bytes()).hexdigest(),
   'cases':results,'sale':sale,'inboxCount':1,'notificationCount':1,
   'runtimeImages':{k:v['Image'] for k,v in l.infos.items()},'scope':'Real isolated local HTTP; HTTPS proven separately, not this lab.'}
  rawreceipt=l.out/'collection-receipt.json';rawreceipt.write_text(json.dumps(receipt,indent=2))
  out=ROOT/'docs/entregable-parte-3/evidencia-publica';out.mkdir(exist_ok=True)
  (out/'coleccion-resultados.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
  print(json.dumps({'receipt':str(rawreceipt),'raw':str(raw),'cases':len(results),'passed':len(results),'source':'actual delivered collection','exit':0}))
 finally:l.close()
if __name__=='__main__':main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
