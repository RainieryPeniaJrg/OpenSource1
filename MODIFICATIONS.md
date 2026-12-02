# AxionERP — ampliación r1 y copia de publicación

El candidato de desarrollo procede de `f82ae237e9409ed02f3ab276661abe2698678057`. El original y sus pruebas/sellos privados permanecen intactos. Esta copia separada incluye API, ERP Blazor SSR, Cliente .NET10 Razor Pages/BFF, notificaciones, mensajería, reportes e instalador v2 de seis roles. JWT del Cliente sólo en servidor.

La copia añade Exhibit A a fuentes propias, avisos adyacentes donde el formato lo exige y mantiene assets/licencias de terceros. Siete rutas heredadas se sanearon con autorización expresa: ejemplos HTTP/documentación usan configuración privada, y cinco fuentes de pruebas sustituyen únicamente literales de credenciales por un helper compartido con generación criptográfica y variables de entorno opcionales. Rutas, métodos y asserts se conservan; no se presenta la copia como repetición de la suite integral original ni como aceptación formal.

`licensing/source-provenance.json` enumera hashes, transformaciones y procedencia. La inserción de cada aviso es reversible; los cambios de credenciales se distinguen de avisos. El contexto publicado difiere del contexto de las imágenes locales probadas; no se afirma identidad binaria ni seis imágenes nuevas en un registro público. MediatR13.0.0 se integra sin modificar su código y los derechos de terceros permanecen en sus textos originales.

## Revision de fuente posterior

Integra helpers y pruebas de contratos R1 (Application, Core y conversiones Blazor). El material y la aceptacion siguen pendientes; la comprobacion de bytes no equivale a ejecutar casos.

## Correccion de dependencia de prueba publica

Se distribuye tests/e2e/parte3-lab-guard.cjs, modulo puro de atestacion requerido por test_e2e_guard.py. No cambia los tests ni ejecuta Docker. Diez metodos de campana siguen requiriendo controles privados no publicados; no se crean recibos ficticios.
