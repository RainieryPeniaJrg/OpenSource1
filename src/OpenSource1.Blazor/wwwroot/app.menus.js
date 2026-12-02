/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
// app.menus.js — cierra los menús <details data-menu> (PageToolbar, TarjetaAcciones) al pulsar fuera o con Esc
// o al salir de él con Tab (Fix-Features B1). Sin este script los menús siguen abriéndose y cerrándose con su propio <summary>.
// Delegación en document (un solo juego de listeners, válido tras la navegación mejorada); en 'enhancedload' (vía
// Blazor.addEventListener) se cierran los que hubieran quedado abiertos.
(() => {
  'use strict';

  if (window.__axionMenus) return;
  window.__axionMenus = true;

  function cerrarTodos(excepto) {
    document.querySelectorAll('details[data-menu][open]').forEach((menu) => {
      if (menu !== excepto) menu.removeAttribute('open');
    });
  }

  document.addEventListener('click', (evento) => {
    const actual = evento.target instanceof Element ? evento.target.closest('details[data-menu]') : null;
    cerrarTodos(actual);
  });

  document.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Escape') return;
    const abierto = document.querySelector('details[data-menu][open]');
    cerrarTodos(null);
    abierto?.querySelector('summary')?.focus();
  });

  // Tab fuera del menú: se cierra. Solo si el foco va a OTRO elemento (relatedTarget no nulo): un clic con ratón en
  // Safari no enfoca enlaces (relatedTarget null) y cerrar ahí impediría seguir el enlace; ese caso lo cubre 'click'.
  document.addEventListener('focusout', (evento) => {
    const menu = evento.target instanceof Element ? evento.target.closest('details[data-menu][open]') : null;
    const destino = evento.relatedTarget;
    if (menu && destino instanceof Node && !menu.contains(destino)) menu.removeAttribute('open');
  });

  if (window.Blazor?.addEventListener) {
    window.Blazor.addEventListener('enhancedload', () => cerrarTodos(null));
  }
})();
