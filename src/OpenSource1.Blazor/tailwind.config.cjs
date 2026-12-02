/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
module.exports = {
  content: ['./Components/**/*.{razor,cs}', './Navigation/**/*.cs', './wwwroot/**/*.js'],
  darkMode: 'class',
  safelist: [
    {pattern: /^(bg|text|border)-(brand|slate|red|rose|amber|emerald|green|blue)-(50|100|200|300|400|500|600|700|800|900)$/, variants:['hover','focus','dark']},
    'animate-fade-in','animate-slide-up','animate-slide-up-slow','animate-slide-in-left','animate-pop','animate-pulse-glow','animate-float'
  ],
  theme: {extend: {
    colors: {brand: {50:'#eef3ff',100:'#dce6ff',200:'#bcd0ff',300:'#8aadff',400:'#567fff',500:'#2f54fc',600:'#2155d9',700:'#1a44c2',800:'#1939a0',900:'#1b337e'}},
    fontFamily: {sans: ['Inter','ui-sans-serif','system-ui','-apple-system','BlinkMacSystemFont','Segoe UI','sans-serif']},
    keyframes: {
      'fade-in': {'0%':{opacity:'0'},'100%':{opacity:'1'}},
      'slide-up': {'0%':{opacity:'0',transform:'translateY(8px)'},'100%':{opacity:'1',transform:'translateY(0)'}},
      'slide-in-left': {'0%':{opacity:'0',transform:'translateX(-8px)'},'100%':{opacity:'1',transform:'translateX(0)'}},
      pop: {'0%':{opacity:'0',transform:'scale(.98)'},'100%':{opacity:'1',transform:'scale(1)'}},
      'pulse-glow': {'0%,100%':{boxShadow:'0 0 0 0 rgba(33,85,217,.2)'},'50%':{boxShadow:'0 0 0 6px rgba(33,85,217,0)'}},
      float: {'0%,100%':{transform:'translateY(0)'},'50%':{transform:'translateY(-3px)'}}
    },
    animation: {'fade-in':'fade-in 180ms ease-out both','slide-up':'slide-up 180ms ease-out both','slide-up-slow':'slide-up 220ms ease-out both','slide-in-left':'slide-in-left 180ms ease-out both','pop':'pop 160ms ease-out both','pulse-glow':'pulse-glow 2s ease-in-out infinite','float':'float 3s ease-in-out infinite'}
  }},
  plugins: []
};
