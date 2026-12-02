/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
/* Optional progressive summary only. Forms/navigation remain ordinary SSR GET/POST. */
(() => {
    'use strict';
    if (window.__axNotificacionesLoaded) return;
    window.__axNotificacionesLoaded = true;
    const interval = 15000;
    let timer = null, flight = null, generation = 0, failures = 0, lastRoot = null;
    const roots = () => [...document.querySelectorAll('[data-ax-notificaciones]')];
    const visible = () => document.visibilityState === 'visible';
    const eligible = () => roots().some(root => root.dataset.stopped !== 'true');
    function stop() {
        generation++;
        if (timer !== null) clearTimeout(timer);
        timer = null;
        if (flight) flight.abort();
        flight = null;
    }
    function text(node, value) {
        if (node && node.textContent !== value) node.textContent = value;
    }
    function render(count, state) {
        const unauthorized = state === 'expired' || state === 'denied';
        for (const root of roots()) {
            const number = root.querySelector('[data-ax-notificaciones-count]');
            const value = count === null ? '' : String(count);
            const changed = number && number.textContent !== value;
            text(number, value);
            const message = state === 'expired' ? 'La sesión ha vencido' : state === 'denied' ? 'Acceso a notificaciones denegado' : state === 'unavailable' ? 'Resumen no disponible' : '';
            text(root.querySelector('[data-ax-notificaciones-status]'), message);
            if (count === null || changed) text(root.querySelector('[data-ax-notificaciones-live]'), count === null ? message : `${value} notificaciones no leídas`);
            root.dataset.state = state;
            if (unauthorized) root.dataset.stopped = 'true';
        }
        if (state !== 'ready') {
            for (const node of document.querySelectorAll('[data-ax-notificaciones-action]')) node.hidden = true;
            for (const node of document.querySelectorAll('[data-ax-notificaciones-protected]')) node.hidden = true;
            // Only a fresh SSR GET may restore withdrawn feed content/actions.
        }
        if (unauthorized) {
            for (const node of document.querySelectorAll('[data-ax-notificaciones-link], a[href="/notificaciones"]')) node.hidden = true;
        }
    }
    function schedule() {
        if (timer === null && !flight && visible() && eligible() && failures < 3)
            timer = setTimeout(poll, interval);
    }
    async function poll() {
        timer = null;
        if (!visible() || !eligible() || flight) return;
        const current = generation, controller = new AbortController();
        flight = controller;
        try {
            const response = await fetch('/notificaciones/resumen', {
                method: 'GET', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
                headers: { Accept: 'application/json' }, signal: controller.signal
            });
            if (current !== generation || controller.signal.aborted) return;
            if (response.status === 401 || response.status === 403) {
                render(null, response.status === 401 ? 'expired' : 'denied'); failures = 3; return;
            }
            if (!response.ok) throw new Error('Summary unavailable');
            // Retain the AbortController through body consumption; headers are not completion.
            const body = await response.json();
            if (current !== generation || controller.signal.aborted) return;
            if (!Number.isSafeInteger(body.noLeidas) || body.noLeidas < 0) throw new Error('Invalid summary');
            failures = 0; render(body.noLeidas, 'ready');
        } catch (_) {
            if (current === generation && !controller.signal.aborted) { failures++; render(null, 'unavailable'); }
        } finally {
            if (flight === controller) {
                // Cancel unread status/error bodies before releasing single flight.
                controller.abort(); flight = null;
                if (current === generation) schedule();
            }
        }
    }
    function sync() {
        stop();
        const root = roots()[0] || null;
        // A fresh authorized SSR entry may recover; hiding/showing the same failed view must not reset its retry bound.
        if (root !== lastRoot || root?.dataset.state === 'ready') failures = 0;
        lastRoot = root;
        schedule();
    }
    document.addEventListener('visibilitychange', sync);
    window.addEventListener('pagehide', stop);
    window.addEventListener('pageshow', sync);
    if (window.Blazor) {
        Blazor.addEventListener('enhancednavigationstart', stop);
        Blazor.addEventListener('enhancedload', sync);
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sync, { once: true });
    else sync();
})();
