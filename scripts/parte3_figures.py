"""Rebuild diagram PNGs and labeled detail crops from delivered originals/JSON."""
import hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
RES=ROOT/'docs/entregable-parte-3/recursos'

def main():
 font=next(p for p in [Path('/usr/share/fonts/TTF/DejaVuSans.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.is_file())
 F=ImageFont.truetype(str(font),27);T=ImageFont.truetype(str(font),38)
 for name in ['arquitectura','secuencia','modelo-er']:
  v=json.loads((RES/(name+'.json')).read_text());im=Image.new('RGB',(1600,850),'white');d=ImageDraw.Draw(im);d.text((50,35),v['title'],font=T,fill='#06265F');boxes=v['boxes']
  for a,b in v['links']:
   xa,ya,wa,ha,_=boxes[a];xb,yb,wb,hb,_=boxes[b];d.line([(xa+wa/2,ya+ha),(xb+wb/2,yb)],fill='#0076A8',width=5)
  for x,y,w,h,lines in boxes:
   d.rounded_rectangle((x,y,x+w,y+h),radius=12,fill='#EDF4FB',outline='#06265F',width=3)
   for i,line in enumerate(lines):d.text((x+18,y+18+i*37),line,font=F,fill='#172B45')
  im.save(RES/(name+'.png'))
 for c in json.loads((RES/'crop-manifest.json').read_text()):
  p=RES/c['source'];assert hashlib.sha256(p.read_bytes()).hexdigest()==c['sourceSha256']
  im=Image.open(p);box=c['rectangle'];assert 0<=box[0]<box[2]<=im.width and 0<=box[1]<box[3]<=im.height
  im.crop(box).save(RES/c['output'])
 print('3 diagrams and6 real-source detail crops rebuilt')
if __name__=='__main__':main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
