/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
/* Progressive accessibility for server-rendered validation. No validation, values,
   binding names, requests or financial calculations are performed in the browser. */
(() => {
    if (window.__axFormsLoaded) return;
    window.__axFormsLoaded = true;

    function enhance() {
        document.querySelectorAll('form').forEach((form, formIndex) => {
            const errors = [...form.querySelectorAll('.validation-message')]
                .filter(message => !message.closest('[data-ax-error-summary]') && message.textContent.trim());
            const links = [];
            errors.forEach((message, index) => {
                // A field message belongs to its nearest single-control group. Never
                // infer a field from translated error text or a different form.
                let group = message.parentElement, controls = [];
                while (group && group !== form) {
                    controls = [...group.querySelectorAll('input:not([type="hidden"]),select,textarea')]
                        .filter(control => control.form === form);
                    if (controls.length) break;
                    group = group.parentElement;
                }
                if (controls.length !== 1) return;
                const control = controls[0];
                if (!control.id) control.id = `ax-field-${formIndex}-${index}`;
                if (!message.id) message.id = `ax-error-${formIndex}-${index}`;
                const described = new Set((control.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean));
                described.add(message.id);
                control.setAttribute('aria-describedby', [...described].join(' '));
                control.setAttribute('aria-invalid', 'true');
                links.push({ id: control.id, text: message.textContent.trim() });
            });
            // Reconcile rather than append: enhanced navigation can retain nodes.
            form.querySelectorAll('[data-ax-error-summary]').forEach(summary => summary.remove());
            if (!links.length) return;
            const summary = document.createElement('div');
            summary.dataset.axErrorSummary = '';
            summary.className = 'ax-error-summary';
            summary.setAttribute('role', 'alert');
            const title = document.createElement('p');
            title.textContent = 'Revise los siguientes campos:';
            summary.append(title);
            const list = document.createElement('ul');
            links.forEach(error => {
                const item = document.createElement('li');
                const link = document.createElement('a');
                link.href = location.href.split('#')[0] + '#' + encodeURIComponent(error.id);
                link.textContent = error.text;
                item.append(link); list.append(item);
            });
            summary.append(list);
            form.prepend(summary);
        });
    }
    document.addEventListener('click', event => {
        const link = event.target.closest('[data-ax-error-summary] a');
        if (!link) return;
        const field = document.getElementById(decodeURIComponent(link.hash.slice(1)));
        if (!field || field.form !== link.closest('form')) return;
        event.preventDefault();
        event.stopPropagation();
        field.focus();
        field.scrollIntoView({ block: 'center', behavior: 'instant' });
    }, true);
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', enhance, { once: true });
    else enhance();
    document.addEventListener('enhancedload', enhance);
    if (window.Blazor) Blazor.addEventListener('enhancedload', enhance);
})();
