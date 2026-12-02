# Construcción y validación controladas

## Inspección sin efectos de instalación

```sh
python3 scripts/axion.py --help
```

Usar únicamente instancias nuevas propias y revisar los argumentos de la CLI antes de instalar. La vía `local-id` requiere los seis IDs exactos presentes en el daemon local; `registry` permanece cerrada mientras falten seis digests de registro reales. `build` usa los fuentes de ESTA copia, cuyo contexto cambia por avisos y saneamiento; no hereda automáticamente los resultados de otra fuente.

## Compilación de host

Con SDK.NET10 y las dependencias de NuGet restauradas, los proyectos de entrada son `src/OpenSource1.Api/OpenSource1.Api.csproj`, `src/OpenSource1.Blazor/OpenSource1.Blazor.csproj`, `src/OpenSource1.Cliente/OpenSource1.Cliente.csproj`, `src/OpenSource1.Worker/OpenSource1.Worker.csproj` y `src/OpenSource1.Bootstrap/OpenSource1.Bootstrap.csproj`. Sus referencias cubren los demás proyectos de producto. Ejecutar builds y fixtures de forma serial y con recursos acotados.

## Alcance de pruebas de esta copia

La compilación no equivale a ejecutar todos los tests. La colección histórica Python incluye pruebas que exigen documentos Office, capturas y recibos privados deliberadamente no publicados; su discovery completo no se declara verde desde este source-only checkout. Se conservan los archivos y asserts originales, sin skips añadidos ni fixtures inventadas. Los módulos autocontenidos del instalador se verifican por selección y recibo explícitos. El lock histórico de cinco roles conserva su ruta para sus propios consumidores; la selección nueva de seis roles requiere `--release-lock deploy/parte3/images.cliente.lock.json` explícito y los IDs presentes en el daemon.

## Credenciales de ejemplos/pruebas

`auth.http` usa la sintaxis `{{$processEnv VARIABLE}}` de VSCode REST Client. Proveer `AXION_DEMO_PASSWORD` por entorno privado para el administrador real; los ejemplos de creación/reset usan variables separadas. No escribir valores en Git ni compartir la clave de una instalación real con tests.

`PublicationCredentials` genera contraseñas de prueba fuertes, separadas por propósito y estables dentro del host de tests. Se pueden suministrar privadamente `AXION_TEST_SEED_PASSWORD`, `AXION_TEST_DATABASE_PASSWORD`, `AXION_TEST_USERPASSWORD1` y `AXION_TEST_USERPASSWORD2`. Para reutilizar un fixture entre invocaciones hace falta mantener sus credenciales privadas compatibles: una contraseña aleatoria nueva no actualiza una base existente. El fixture histórico usa nombre/puerto fijos; NO ejecutarlo en un equipo donde esos recursos pertenezcan a otra sesión. La copia no cambia permisos, roles ni asserts para ocultar esa condición.

## Backup, upgrade y recuperación

Usar comandos nativos y recibos autenticados; productor exit0 no demuestra admisión ni restore. Conservar el archivo cifrado y su clave en canales privados separados. Nunca restaurar sobre una instalación existente/parcial ni borrar recursos para eludir una colisión. Las rutas privadas requieren ownership correcto, ausencia de symlinks y permisos explícitos. La identidad/Serve de Tailscale no se clona ni se reescribe por un upgrade de aplicación.
