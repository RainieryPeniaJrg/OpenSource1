#!/usr/bin/env python3
"""Build six local immutable image IDs, serially, from one safe v2 context."""
import argparse,json,os,subprocess,tarfile,time
from pathlib import Path
from parte3.config import ConfigError,private_write
from parte3.release_v2 import create_context_v2,ROLES,validate_lock
from parte3 import runtime

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,required=True);parser.add_argument('--platform',choices=['linux/amd64'],required=True);parser.add_argument('--builder',required=True);args=parser.parse_args()
    out=args.output_dir.resolve()
    if out.exists() and any(out.iterdir()):raise ConfigError('Release output must be new/empty; previous evidence is immutable.')
    out.mkdir(parents=True,exist_ok=True,mode=0o700)
    manifest=create_context_v2(runtime.ROOT,out/'context.tar');runtime.write_json(out/'context-manifest.json',manifest)
    release='p3c-'+manifest['sourceManifestSha256'][:16];context=out/'context';context.mkdir(mode=0o700)
    with tarfile.open(out/'context.tar') as archive:archive.extractall(context,filter='data')
    if runtime.docker(['buildx','inspect',args.builder],check=False).returncode:
        runtime.docker(['buildx','create','--name',args.builder,'--driver','docker-container','--driver-opt','memory=2g,memory-swap=3g,cpu-quota=100000,cpu-period=100000'])
    lock={'schemaVersion':2,'releaseId':release,'sourceManifestSha256':manifest['sourceManifestSha256'],'platform':args.platform,'images':{}}
    for role in ROLES:
        name='blazor' if role=='web' else role;tag='axionerp-t4-'+role+':'+release
        log=out/('build-'+role+'.log');start=time.time_ns()
        command=['docker','buildx','build','--builder',args.builder,'--progress','plain','--load','--platform',args.platform,'-t',tag,'-f',str(context/('Dockerfile.'+name)),str(context)]
        with log.open('wb') as stream:p=subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,env=runtime.clean_environment(),timeout=900)
        runtime.write_json(out/('build-'+role+'-receipt.json'),{'command':command,'pid':os.getpid(),'started':start,'ended':time.time_ns(),'exit':p.returncode})
        if p.returncode:raise ConfigError('Build failed; retained raw '+str(log))
        image=json.loads(runtime.docker(['image','inspect',tag]).stdout)[0]
        if image['Architecture']!='amd64' or image['Os']!='linux':raise ConfigError('Image platform mismatch.')
        lock['images'][role]={'repository':'ghcr.io/rainierypeniajrg/axionerp-'+name,'registryDigest':None,'localImageId':image['Id'],'effectiveReference':image['Id']}
        print(role,image['Id'],flush=True)
    validate_lock(lock);runtime.write_json(out/'images.lock.json',lock)
    print(json.dumps({'releaseId':release,'lock':str(out/'images.lock.json'),'sourceManifestSha256':manifest['sourceManifestSha256'],'transport':'local-id','published':False}),flush=True)
if __name__=='__main__':main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
