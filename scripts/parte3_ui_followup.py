"""Finish a retained UI campaign without repeating frozen originals unnecessarily.
Run after parte3_ui_campaign.py; waits for its durable receipt, then re-executes the
complete T13 gate with the corrected UI-only assertion and unchanged product build.
"""
import json,os,subprocess,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'.local/parte3/recovery-20261117'

def main():
 os.umask(0o077); pointer=json.loads((BASE/'final-ui-lab-pointer.json').read_text()); campaign=Path(pointer['campaign'])
 deadline=time.monotonic()+600
 while not (campaign/'receipt.json').exists():
  if time.monotonic()>deadline:raise RuntimeError('original campaign still incomplete; no duplication allowed')
  time.sleep(2)
 original=json.loads((campaign/'receipt.json').read_text());print('original campaign',original['failures'],flush=True)
 if any(n!='T13' for n in original['failures']):raise RuntimeError('Original/browser/build failure remains; inspect retained logs')
 out=BASE/('ui-followup-'+str(time.time_ns()));out.mkdir(mode=0o700)
 env=dict(os.environ,DOTNET_PROCESSOR_COUNT='2',DOTNET_GCHeapHardLimit='0x20000000')
 log=(out/'lab.log').open('x');controller=subprocess.Popen(['python3','scripts/parte3_web_lab.py','--evidence',str(out),'--lifetime','1800'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
 try:
  deadline=time.monotonic()+120
  while not list(out.glob('ui-lab-*/state.json')):
   if controller.poll() is not None or time.monotonic()>deadline:raise RuntimeError('followup lab not ready')
   time.sleep(.2)
  private=next(out.glob('ui-lab-*/state.json')).parent
  with (out/'T13.log').open('x') as stream:p=subprocess.run(['python3','scripts/parte3_verify.py','--task','T13'],cwd=ROOT,env=dict(env,AXION_UI_LAB=str(private)),stdout=stream,stderr=subprocess.STDOUT)
  (out/'receipt.json').write_text(json.dumps({'exit_code':p.returncode,'supersedes_T13_assertion_only':str(campaign/'receipt.json'),'private':str(private),'binary_identity':json.loads((private/'state.json').read_text())['binaries']},indent=2))
  (BASE/'ui-followup-pointer.json').write_text(json.dumps({'out':str(out),'private':str(private),'exit_code':p.returncode},indent=2));print('T13 followup',p.returncode,str(out),flush=True)
  if p.returncode:return p.returncode
 finally:
  for p in out.glob('ui-lab-*/state.json'):(p.parent/'close.request').write_text('followup complete; preserve data\n')
  try:controller.wait(timeout=30)
  except subprocess.TimeoutExpired:pass
  log.close()
 # Local image only. Existing owned builder has independent resource limits.
 name='axion-parte3-owned-build-20261117'
 docker_env=dict(env)
 with (out/'builder-inspect.log').open('x') as stream:subprocess.run(['docker','buildx','inspect',name],env=docker_env,stdout=stream,stderr=subprocess.STDOUT,check=True)
 image_tag=os.environ.get('AXION_UI_IMAGE_TAG','axionerp-blazor:ui-followup')
 command=['docker','buildx','build','--builder',name,'--load','-f','Dockerfile.blazor','-t',image_tag,'--metadata-file',str(out/'image-metadata.json'),'--iidfile',str(out/'image-id.txt'),'.']
 with (out/'image-build.log').open('x') as stream:r=subprocess.run(command,cwd=ROOT,env=docker_env,stdout=stream,stderr=subprocess.STDOUT)
 image={'command':command,'exit_code':r.returncode}
 if r.returncode==0:image['inspect']=json.loads(subprocess.check_output(['docker','image','inspect',image_tag],env=docker_env,text=True))
 (out/'image-receipt.json').write_text(json.dumps(image,indent=2));print('local image',r.returncode,flush=True)
 return r.returncode
if __name__=='__main__':raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
