/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
(() => {
  'use strict';
  if (window.__axionShell) return;
  window.__axionShell = true;
  const desktop = window.matchMedia('(min-width: 1024px)');
  let dialog = null;
  let lastTrigger = null;
  const root = () => document.documentElement;
  const panel = () => document.querySelector('[data-ax-sidebar-panel]');
  const toggle = () => document.getElementById('sidebar-toggle');
  const drawerOpen = () => !desktop.matches && !!toggle()?.checked;
  const focusables = el => Array.from(el?.querySelectorAll('a[href],button,input,select,textarea,summary,[tabindex]') || [])
    .filter(node => !node.matches(':disabled,[tabindex="-1"]') && node.getClientRects().length > 0 && !node.closest('[inert]') && getComputedStyle(node).visibility !== 'hidden');
  const firstFocus = el => (focusables(el)[0] || el)?.focus({ preventScroll: true });
  function remember(target) {
    lastTrigger = {
      id: target.id, testid: target.getAttribute('data-testid'),
      href: target.getAttribute('href'), title: target.getAttribute('title')
    };
  }
  function restoreTrigger() {
    if (!lastTrigger) return;
    let target;
    if (lastTrigger.id) target = document.getElementById(lastTrigger.id);
    if (!target && lastTrigger.testid) target = document.querySelector(`[data-testid="${CSS.escape(lastTrigger.testid)}"]`);
    if (!target && lastTrigger.href) target = Array.from(document.querySelectorAll('a[href]')).find(a => a.getAttribute('href') === lastTrigger.href);
    if (!target && lastTrigger.title) target = document.querySelector(`button[title="${CSS.escape(lastTrigger.title)}"]`);
    target?.focus({ preventScroll: true });
    lastTrigger = null;
  }
  function setCookie(name, value) {
    document.cookie = `${name}=${value}; path=/; max-age=31536000; samesite=lax${location.protocol === 'https:' ? '; secure' : ''}`;
  }
  function refresh() {
    const side = panel();
    const open = drawerOpen();
    if (desktop.matches && toggle()) toggle().checked = false;
    if (side) {
      side.inert = desktop.matches ? root().dataset.axSidebar === 'collapsed' : !open;
      if (open) { side.setAttribute('role', 'dialog'); side.setAttribute('aria-modal', 'true'); }
      else { side.removeAttribute('role'); side.removeAttribute('aria-modal'); }
    }
    document.querySelectorAll('[data-ax-drawer-toggle]').forEach(el => el.setAttribute('aria-expanded', String(open)));
    document.querySelectorAll('[data-ax-main-shell],[data-ax-mobile-header]').forEach(el => { el.inert = open; });
    document.body.classList.toggle('ax-drawer-open', open);
    const next = document.querySelector('[data-ax-dialog]');
    if (next !== dialog) {
      const previous = dialog;
      dialog = next;
      if (dialog) requestAnimationFrame(() => { if (dialog?.isConnected) firstFocus(dialog); });
      else if (previous) requestAnimationFrame(restoreTrigger);
    }
  }
  function setDrawer(open, restore) {
    if (toggle()) toggle().checked = open;
    refresh();
    if (open) firstFocus(panel());
    else if (restore) document.querySelector('[data-ax-drawer-toggle]')?.focus({ preventScroll: true });
  }
  // Capture before enhanced navigation: this action belongs to the current
  // document, including its unsaved fields, not to the global <base> URL.
  document.addEventListener('click', event => {
    const link = event.target instanceof Element ? event.target.closest('a.ax-skip-link') : null;
    if (!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const main = document.getElementById('main-content');
    if (!main) return;
    event.preventDefault();
    const url = new URL(location.href);
    url.hash = 'main-content';
    if (url.href !== location.href) history.pushState(history.state, '', url.href);
    main.focus({ preventScroll: true });
    main.scrollIntoView({ block: 'start' });
  }, true);
  document.addEventListener('click', event => {
    const target = event.target instanceof Element ? event.target.closest('button,a') : null;
    if (!target) return;
    if (target.matches('button[data-ax-drawer-toggle]')) { event.preventDefault(); setDrawer(!drawerOpen(), true); return; }
    if (target.matches('button[data-ax-drawer-close]')) { event.preventDefault(); setDrawer(false, true); return; }
    if (target.matches('button[data-ax-theme]')) {
      event.preventDefault();
      const dark = root().classList.toggle('dark');
      setCookie('axionerp-theme', dark ? 'dark' : 'light');
      window.dispatchEvent(new CustomEvent('axion:themechange'));
      return;
    }
    if (target.matches('button[data-ax-sidebar]')) {
      event.preventDefault();
      const collapsed = target.dataset.axSidebar === 'hide';
      root().dataset.axSidebar = collapsed ? 'collapsed' : 'expanded';
      setCookie('axionerp-sidebar', root().dataset.axSidebar);
      refresh();
      requestAnimationFrame(() => collapsed ? document.querySelector('[data-ax-sidebar-reopen]')?.focus() : firstFocus(panel()));
      return;
    }
    if (!target.closest('[data-ax-dialog]')) remember(target);
    if (target.matches('a[href]') && target.closest('[data-ax-sidebar-panel]') && drawerOpen()) setDrawer(false, false);
  });
  document.addEventListener('keydown', event => {
    const active = dialog?.isConnected ? dialog : drawerOpen() ? panel() : null;
    if (!active) return;
    if (event.key === 'Escape') {
      event.preventDefault(); event.stopPropagation();
      if (dialog) dialog.querySelector('[data-ax-dialog-cancel]')?.click();
      else setDrawer(false, true);
      return;
    }
    if (event.key !== 'Tab') return;
    const nodes = focusables(active);
    const first = nodes[0], last = nodes[nodes.length - 1];
    if (!first) { event.preventDefault(); active.focus(); return; }
    if (!active.contains(document.activeElement) || (event.shiftKey && document.activeElement === first)) {
      event.preventDefault(); (event.shiftKey ? last : first).focus();
    } else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  }, true);
  document.addEventListener('focusin', event => {
    const active = dialog?.isConnected ? dialog : drawerOpen() ? panel() : null;
    if (active && !active.contains(event.target)) firstFocus(active);
  });
  desktop.addEventListener('change', () => setDrawer(false, false));
  window.addEventListener('pageshow', refresh);
  if (window.Blazor?.addEventListener) window.Blazor.addEventListener('enhancedload', refresh);
  else document.addEventListener('enhancedload', refresh);
  refresh();
})();
