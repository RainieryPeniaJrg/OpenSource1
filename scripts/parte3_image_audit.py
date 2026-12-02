"""Real layer/history/export audit. Private scans never print matched secret bytes."""
import argparse,hashlib,json,os
from pathlib import Path
import subprocess,sys,tarfile,time,uuid
sys.path.insert(0,str(Path(__file__).resolve().parent))
from parte3 import runtime
from parte3.config import load,private_write,ConfigError
from parte3.release import create_context

def scan_stream(stream,needles):
    found=set();prior=b'';width=max(map(len,needles),default=1)
    while True:
        chunk=stream.read(1024*1024)
        if not chunk:break
        block=prior+chunk
        found.update(i for i,n in enumerate(needles) if n in block)
        prior=block[-width:]
    return sorted(found)

def scan_tar(path,needles):
    hits=[];files=0
    with tarfile.open(path,mode='r|*') as archive:
        for member in archive:
            if not member.isfile():continue
            files+=1
            parts=Path(member.name).parts
            if any(x in ('.local','.superpowers','backups') for x in parts) or member.name.startswith(('app/storage/uploads/','app/storage/keys/')):
                hits.append({'class':'private-path','path':member.name})
            match=scan_stream(archive.extractfile(member),needles)
            if match:hits.append({'class':'secret-bytes','path':member.name,'inputIndices':match})
    return {'files':files,'hits':hits}

def private_needles(data,canary):
    needles=[canary.encode()]
    for cfg in data.glob('*/instance.json'):
        config=json.loads(cfg.read_text())
        values=list(config['secrets'].values())
        probe=config.get('verificationCredentials',{}).get('password')
        if probe:values.append(probe)
        for value in values:
            for encoded in (value.encode(),__import__('base64').b64encode(value.encode())):
                if encoded not in needles:needles.append(encoded)
    return needles


def final_image_ids(lock):
    """Audit exactly the release's verified immutable config IDs, never its tags."""
    return runtime.locked_image_ids(lock)


def saved_image_manifest(archive,identity):
    """Bind config OR containerd manifest/index ID through hashed OCI descriptors.

    The backwards-compatible manifest.json is not an identity authority. Every
    selected OCI descriptor, config and layer is verified against its own bytes.
    """
    import re
    def blob(descriptor):
        digest=descriptor['digest']
        if not re.fullmatch(r'sha256:[0-9a-f]{64}',digest):raise ConfigError('Invalid OCI descriptor digest.')
        name='blobs/sha256/'+digest[7:]
        with archive.extractfile(name) as stream:
            actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if 'sha256:'+actual!=digest or archive.getmember(name).size!=descriptor['size']:
            raise ConfigError('Saved OCI descriptor bytes differ from immutable digest.')
        return name
    try:
        entries=json.load(archive.extractfile('manifest.json'))
        if len(entries)!=1:raise ConfigError('Saved image selection is ambiguous.')
        entry=entries[0]
        with archive.extractfile(entry['Config']) as stream:config_digest='sha256:'+hashlib.file_digest(stream,'sha256').hexdigest()
        if config_digest==identity:return entry
        index=json.load(archive.extractfile('index.json'))
        selected=[d for d in index['manifests'] if d['digest']==identity]
        if len(selected)!=1:raise ConfigError('Selected immutable image is absent from saved OCI index.')
        descriptor=selected[0]
        for _ in range(8):
            value=json.load(archive.extractfile(blob(descriptor)))
            if 'manifests' not in value:break
            candidates=[d for d in value['manifests'] if d.get('platform',{}).get('os')=='linux' and d.get('platform',{}).get('architecture')=='amd64']
            if len(candidates)!=1:raise ConfigError('Saved OCI platform selection is ambiguous.')
            descriptor=candidates[0]
        else:raise ConfigError('Saved OCI descriptor chain too deep.')
        config=blob(value['config'])
        layers=[blob(d) for d in value['layers']]
        if entry['Config']!=config or config_digest!=value['config']['digest'] or entry['Layers']!=layers:
            raise ConfigError('Docker-save pointers differ from selected immutable OCI image.')
        return entry
    except (KeyError,ValueError,TypeError,OSError,tarfile.TarError) as error:
        raise ConfigError('Saved immutable image evidence invalid: '+type(error).__name__) from None


def run(instance='tailnet',builder=None):
    root=runtime.ROOT;data=root/'.local/parte3/instances';c=load(data,instance)
    out=root/'.local/parte3/recovery-20261117'/('image-audit-'+str(time.time_ns()));out.mkdir(mode=0o700)
    canary='AXION_SYNTHETIC_CANARY_'+uuid.uuid4().hex
    for rel in ['.local/audit-canary.env','.superpowers/audit-canary.env','src/OpenSource1.Api/.env.canary','src/OpenSource1.Api/logs/canary.log','src/OpenSource1.Api/bin/canary','src/OpenSource1.Blazor/storage/uploads/canary.txt','backups/canary.dump']:
        private_write(root/rel,canary)
    # This exact EMPTY migration sentinel is shipped by the pinned vendor SDK
    # layer, not a private workspace/cache file. Verify provenance live; never
    # except a directory, a nonempty file, a secret match or another layer.
    vendor_image='mcr.microsoft.com/dotnet/sdk:10.0@sha256:747cbade5bfd918a175ac32f8f1d931edec2c7d0d5397a3de72eaef1ac1f66d2'
    runtime.docker(['run','--rm','--label','axion.parte3.scope=image-audit','--network','none','--read-only','--memory','64m','--cpus','0.25','--pids-limit','32','--entrypoint','/bin/sh',vendor_image,'-c','test -f /root/.local/share/NuGet/Migrations/1 && test ! -s /root/.local/share/NuGet/Migrations/1'])
    needles=private_needles(data,canary)
    manifest=create_context(root,out/'context.tar');private_write(out/'context-manifest.json',json.dumps(manifest,indent=2))
    reports=[{'kind':'context',**scan_tar(out/'context.tar',needles)}]
    lock=json.loads((root/'deploy/parte3/images.lock.json').read_text())
    if manifest['sourceManifestSha256']!=lock['sourceManifestSha256']:raise ConfigError('Source/image lock drift before audit.')
    context=out/'product-context'
    context.mkdir(mode=0o700)
    with tarfile.open(out/'context.tar') as archive:
        archive.extractall(context,filter='data')
    images=[(s,'final',identity) for s,identity in final_image_ids(lock).items()]
    for service,dockerfile in [('api','api'),('web','blazor'),('worker','worker'),('bootstrap','bootstrap')]:
        for stage in (['build','assets'] if service=='web' else ['build']):
            tag=f'axionerp-audit-{dockerfile}-{stage}:'+lock['releaseId']
            log=out/(service+'-'+stage+'.log')
            with log.open('wb') as stream:
                result=subprocess.run(['docker','buildx','build','--builder',builder,'--target',stage,'--load','--platform','linux/amd64','-t',tag,'-f',str(context/('Dockerfile.'+dockerfile)),str(context)],env=runtime.clean_environment(),stdout=stream,stderr=subprocess.STDOUT)
            if result.returncode:raise ConfigError('Stage audit build failed: '+str(log))
            images.append((service,stage,tag))
    seen={}
    for service,stage,tag in images:
        imageid=json.loads(runtime.docker(['image','inspect',tag]).stdout)[0]['Id']
        history=runtime.docker(['history','--no-trunc',imageid]).stdout
        history_path=out/(service+'-'+stage+'-history.txt');history_path.write_bytes(history)
        if any(n in history for n in needles):raise ConfigError('Secret found in image history; private audit halted.')
        saved=out/(service+'-'+stage+'-save.tar');runtime.docker(['image','save','-o',str(saved),imageid])
        layers=[]
        with tarfile.open(saved) as archive:
            im=saved_image_manifest(archive,imageid)
            for name in [im['Config']]:
                match=scan_stream(archive.extractfile(name),needles)
                if match:layers.append({'layer':name,'hits':match})
            for layer in im['Layers']:
                if layer not in seen:
                    stream=archive.extractfile(layer)
                    hits=[];files=0
                    with tarfile.open(fileobj=stream,mode='r|*') as content:
                        for member in content:
                            if not member.isfile():continue
                            files+=1
                            vendor_marker=(member.name=='root/.local/share/NuGet/Migrations/1' and member.size==0 and layer=='blobs/sha256/aa348bf96432f6cbe8a2cc3c647b7bc555ab7b44febdba507ccd524ce8040218')
                            bad=any(x in ('.local','.superpowers','backups') for x in Path(member.name).parts) and not vendor_marker
                            found=scan_stream(content.extractfile(member),needles)
                            if bad or found:hits.append({'path':member.name,'class':'private-path' if bad else 'secret-bytes','inputIndices':found})
                    seen[layer]={'files':files,'hits':hits}
                layers.append({'layer':layer,**seen[layer]})
        with saved.open('rb') as stream:saved_sha256=hashlib.file_digest(stream,'sha256').hexdigest()
        reports.append({'kind':'image','service':service,'stage':stage,'imageId':imageid,'saveSha256':saved_sha256,'layers':layers,'historySha256':hashlib.sha256(history).hexdigest()})
        if stage=='final':
            name='axion-audit-'+uuid.uuid4().hex[:12]
            cid=runtime.docker(['create','--name',name,'--label','axion.parte3.scope=image-audit','--memory','128m','--cpus','0.25','--pids-limit','32',imageid]).stdout.decode().strip()
            exported=out/(service+'-export.tar')
            try:runtime.docker(['export','-o',str(exported),cid]);reports.append({'kind':'export','service':service,**scan_tar(exported,needles)})
            finally:
                info=json.loads(runtime.docker(['inspect',cid]).stdout)[0]
                if info['Config']['Labels'].get('axion.parte3.scope')=='image-audit':runtime.docker(['rm',cid])
    failures=[]
    for report in reports:
        if report.get('hits') or any(x.get('hits') for x in report.get('layers',[])):failures.append(report.get('service',report['kind']))
    receipt={'reports':reports,'distinctLayersScanned':len(seen),'syntheticCanary':True,'realPrivateValuesScanned':True,'failures':failures,'sourceManifestSha256':lock['sourceManifestSha256'],'vendorEmptySdkSentinel':{'image':vendor_image,'path':'root/.local/share/NuGet/Migrations/1','size':0,'layer':'sha256:aa348bf96432f6cbe8a2cc3c647b7bc555ab7b44febdba507ccd524ce8040218','liveUpstreamEmptyFileVerified':True}}
    private_write(out/'receipt.json',json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'receipt':str(out/'receipt.json'),'reports':len(reports),'distinctLayers':len(seen),'failures':failures}))
    return 1 if failures else 0

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--instance',default='tailnet');p.add_argument('--builder',required=True);a=p.parse_args();sys.exit(run(a.instance,a.builder))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
