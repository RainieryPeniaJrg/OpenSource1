<!--
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
-->
# Instalador Parte 3 — contrato operativo

## Requisitos y alcance verificado

Python 3.12 o posterior, Docker Engine con Compose y, para `--source build`, Buildx. OpenSSL es necesario para backup/restore cifrado. No hace falta instalar .NET, EF, Node ni paquetes Python en el host para ejecutar el instalador: las compilaciones ocurren en contenedores. Los runners de desarrollo T14/T15 sí requieren el SDK y las dependencias de navegador de la campaña.

La plataforma ejercitada en esta fase es **Linux x86-64**. Las instrucciones no certifican macOS, WSL, Docker Desktop ni arm64. No se utilizan rutas personales ni sintaxis fish en la interfaz del instalador. El contexto/configuración Docker se seleccionan mediante las opciones normales del cliente (`DOCKER_CONTEXT`, `DOCKER_CONFIG`), sin cambiar la selección global.

## Acciones

Desde la raíz del paquete o del candidato:

```sh
python3 scripts/axion.py doctor --instance demo
python3 scripts/axion.py up --instance demo --profile demo --source build
python3 scripts/axion.py status --instance demo
python3 scripts/axion.py seed --instance demo --profile demo
python3 scripts/axion.py verify --instance demo
python3 scripts/axion.py backup --instance demo
python3 scripts/axion.py stop --instance demo
```

`--instance` acepta 1–32 caracteres minúsculos, números o guiones y debe comenzar con letra o número. `--data-dir` permite elegir el almacenamiento privado; el valor predeterminado es `.local/parte3/instances`. `--builder` permite usar un builder propio ya acotado. Sin él, el instalador prepara un builder específico de la instancia con límites de memoria y CPU, nunca selecciona un builder global.

`doctor` no crea la instalación. `up` crea secretos una sola vez y los conserva. No hay acción `reset`. Configuración incompleta, débil, incompatible con el volumen o con la identidad de red, puertos ocupados y colisiones de recursos producen rechazo conservador. No sustituir archivos privados por una nueva configuración para recuperar una contraseña olvidada. `stop` detiene únicamente contenedores con proyecto y etiqueta de propietario exactos; no elimina redes, volúmenes, backups ni el nodo externo adoptado.

Las variables heredadas `COMPOSE_FILE`, `COMPOSE_PROFILES`, `COMPOSE_PROJECT_NAME`, `COMPOSE_ENV_FILES` y overrides de aplicación no deciden el destino. Se generan un env-file no secreto y un Compose efectivo explícitos. El servicio administrativo bootstrap es opt-in; no hay laboratorios ni inyectores en el arranque normal.

## Perfiles y redes

- `base`: esquema, catálogos y administrador; `demo`: agrega los usuarios/datos de demostración mediante los coordinadores existentes. El perfil se conserva en la configuración y no se cambia silenciosamente al repetir `up`.
- Local: HTTP **solo loopback**, perfiles de servidor Development para la prueba local; no es un sustituto de HTTPS remoto. Una red de ingreso local solo para API/web permite publicar sus dos puertos. PostgreSQL, RabbitMQ y workers permanecen en una segunda red interna, sin puertos publicados.
- Publicado: Production, hostname privado exclusivo y HTTPS. API/web se conectan al ingress del nodo propio y a backend interno. No hay publicaciones host. La base interna de los clientes SSR sigue siendo `http://api:8080/`; las URL públicas no se usan para llamadas servidor→servidor.
- El bootstrap autentica por TCP, crea/verifica ambas bases y migra/siembra de forma explícita. API/worker no migran ni reseedean al arrancar. Readiness comprueba schema, roles y perfil; el estado integral comprueba además la suscripción real del consumidor. Broker caído degrada mensajería, no revierte ventas.
- Cada contenedor tiene límites explícitos y el trabajo pesado se serializa. Los workers usan roles PostgreSQL no superuser con permisos sobre integración y usuarios RabbitMQ sin privilegios administrativos, limitados al vhost/recursos propios.

## Publicación privada existente

```sh
python3 scripts/axion.py up --instance tailnet --profile demo --source build --tailnet
```

Esta acción **adopta** un nodo exclusivo ya autorizado, verifica su identidad/configuración y solo configura sus dos mappings Serve. No ejecuta login/enrollment, no clona estado y no modifica Serve del host. Para un equipo nuevo hay que provisionar una identidad NUEVA por canal real del propietario; `docker-compose.parte3.tailnet.yml` es un bootstrap opcional que exige subnet/IP libres explícitas. No copiar el volumen Tailscale de otra instalación.

El gateway comparte namespace de red con el daemon userspace, escucha únicamente en loopback 18080/18081 y normaliza un solo conjunto XFF/XFP. La imagen derivada de Caddy elimina `cap_net_bind_service` del binario: no se añade esa capacidad para usar puertos altos. Autoridad/Origin exactos, proxy IP explícita, ForwardLimit=1 y cookies Secure/HttpOnly se conservan. No hay CORS/proxy wildcard, Funnel, TLS inseguro ni JWT en JavaScript del producto.

`deploy/parte3/images.lock.json` distingue IDs locales de digests de registry. **Un digest remoto null significa publicación/pull pendientes**, no una imagen disponible. `up --source registry` rechaza ese estado antes de crear la instancia y no cae a build o tags históricos. El pull público anónimo de una release publicada pertenece al gate T18.

## Configuración privada

`<data-dir>/<instance>/instance.json`, `private/*.json`, `private/db-password`, `private/rabbitmq.conf`, `broker/.erlang.cookie`, `storage/keys` y `storage/uploads` son privados. Los procesos no reciben contraseñas por argv ni variables Compose; se montan archivos de configuración de cada servicio. Se usa UID/GID del operador para leer archivos 0600 y escribir almacenamiento propio en Linux. Mantener la raíz privada 0700 o ACL equivalente; no publicar este árbol ni incluirlo en imágenes, Git o documentos.

La identidad Tailscale persistente pertenece a su volumen específico y no forma parte del backup portable. Las sesiones web son de memoria: tras reiniciar es normal volver a iniciar sesión. Las claves de DataProtection sí son persistentes.

## Backup y restore nuevo explícito

`backup` conserva qué writers estaban activos, detiene solo esos writers, realiza dumps autenticados TCP de App e Identity y copia uploads/keys/config. También detiene solo el broker propio para capturar **mensajes** de quorum/retry/DLQ, no solamente definiciones. Luego restablece únicamente los servicios que estaban activos.

El resultado es `backups/<id>/backup.tar.enc`, AES-256-CBC/PBKDF2 mediante OpenSSL, con manifiesto SHA-256 del contenido protegido. La clave privada vive en `<data-dir>/.backup-key`, **fuera del archivo**. Hay que conservar una copia segura independiente de ambos; la fase local no acredita backup off-host. Los hashes verifican integridad del contenido restaurado; no son una firma de origen de terceros.

```sh
python3 scripts/axion.py backup --instance demo --restore-to ensayo-nuevo --archive RUTA_PRIVADA_AL_ARCHIVO
python3 scripts/axion.py verify --instance ensayo-nuevo
python3 scripts/axion.py stop --instance ensayo-nuevo
```

El destino debe ser nuevo, explícito y sin recursos/datos previos. Se verifican rutas, tipos de miembros y hashes antes de crear recursos. No se utiliza `pg_restore --clean` ni se monta un volumen original en escritura. Se conservan nombre de nodo/cookie del broker en la **red aislada nueva** para restaurar quorum; la identidad Tailscale no se clona. Restore no ejecuta un seed para ocultar pérdidas de datos: verifica el perfil restaurado, login y catálogo. El runner T15 además contrasta libros/usuarios, archivos y entrega de un mensaje pendiente.

## Verificación y límites del relevo

```sh
python3 scripts/parte3_verify.py --installation --instance demo
python3 scripts/parte3_verify.py --task T14
python3 scripts/parte3_verify.py --task T15
```

El primer comando es el modo instalado: se resuelve antes de importar el workspace de campaña, `fcntl` o herramientas de desarrollo. No representa la suite original completa. T14/T15 son gates de desarrollo con logs/TRX/casos y auditoría real de contexto/capas/history/export. La regresión original completa, crash/upgrade compuesto, publicación GHCR, pull anónimo y aceptación desde el dispositivo de Ray siguen perteneciendo a las fases posteriores. El checkout original y sus entradas congeladas no se modifican.
