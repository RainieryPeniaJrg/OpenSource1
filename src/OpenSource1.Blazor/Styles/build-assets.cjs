/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const root = path.resolve(__dirname, '..');
const vendor = path.join(root, 'wwwroot/vendor');
fs.mkdirSync(path.join(vendor, 'fonts'), {recursive:true});
fs.mkdirSync(path.join(vendor, 'licenses'), {recursive:true});
for (const weight of [400,500,600,700,800]) {
    const name = `inter-latin-${weight}-normal.woff2`;
    fs.copyFileSync(path.join(root,'node_modules/@fontsource/inter/files',name),path.join(vendor,'fonts',name));
}
fs.copyFileSync(path.join(root,'node_modules/@fontsource/inter/LICENSE'),path.join(vendor,'licenses/Inter-OFL.txt'));
fs.copyFileSync(path.join(root,'node_modules/chart.js/LICENSE.md'),path.join(vendor,'licenses/Chartjs-MIT.txt'));
fs.copyFileSync(path.join(root,'node_modules/tailwindcss/LICENSE'),path.join(vendor,'licenses/Tailwind-MIT.txt'));
fs.copyFileSync(path.join(root,'node_modules/chart.js/dist/chart.umd.js'),path.join(vendor,'chart.umd.js'));
cp.execFileSync(process.execPath,[path.join(root,'node_modules/tailwindcss/lib/cli.js'),'-c',path.join(root,'tailwind.config.cjs'),'-i',path.join(root,'Styles/input.css'),'-o',path.join(root,'wwwroot/ui.css'),'--minify'],{cwd:root,stdio:'inherit'});
const faces = [400,500,600,700,800].map(w=>`@font-face{font-family:Inter;font-style:normal;font-weight:${w};font-display:swap;src:url('/vendor/fonts/inter-latin-${w}-normal.woff2') format('woff2');}`).join('\n');
const css = fs.readFileSync(path.join(root,'wwwroot/ui.css'),'utf8');
fs.writeFileSync(path.join(root,'wwwroot/ui.css'),faces+'\n'+fs.readFileSync(path.join(root,'Styles/tokens.css'),'utf8')+'\n'+css);
console.log('Local UI assets built with pinned packages; no CDN runtime dependency.');
