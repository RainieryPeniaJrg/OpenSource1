# AxionERP — ampliación r1 para validación

ERP .NET10/Blazor SSR, API REST, cliente separado Razor Pages/BFF, PostgreSQL y mensajería RabbitMQ con relay/consumidor. El Cliente conserva JWT sólo en el servidor. Incluye bandejas de notificaciones para Administradores/Supervisores y exportación PDF/XLSX de reportes con registros reales.

## Alcance de esta rama

Copia saneada de publicación autorizada por el propietario; no contiene claves, configuración privada, datos, backups, identidad Tailscale, evidencias crudas, documentos Office ni capturas privadas. El desarrollo original y sus sellos no se reescriben. Consulte `MODIFICATIONS.md`, `BUILD-VALIDATE.md`, `PUBLICATION-STATUS.json`, `LICENSE`, `NOTICE` y `licensing/source-provenance.json`.

El funcionamiento local y la demostración tienen evidencia privada propia. La publicación de esta rama NO implica aceptación formal T6/T7, un restore operacional probado, seis imágenes públicas nuevas, instalación multiplataforma ni auditoría jurídica universal. `deploy/parte3/images.cliente.lock.json` identifica las seis imágenes locales reales con `registryDigest=null`; no intercambiar esos IDs por digests de registro.

## Fuentes y herramientas

Python3, Docker Engine/Compose y .NET SDK10 para compilación/pruebas de host. Dockerfiles fijan sus imágenes base. No se necesita .NET en el host para un build Docker. Los ocho proyectos de producto, los tests y la CLI están incluidos; bin/obj/node_modules y datos operativos quedan fuera. Los tests conservados pueden requerir fixtures Docker específicos: nunca ejecutarlos contra instalaciones o puertos ajenos.

## Acceso y seguridad

El despliegue Tailscale se configura de forma privada para cada nodo exclusivo. No se incluye una identidad reutilizable ni contraseña común. PostgreSQL/RabbitMQ/relay/consumidor permanecen internos; sólo ERP/Cliente y API/Scalar son superficies humanas. No utilizar Funnel, wildcard CORS, TLSoff, ni cambiar Serve global para facilitar una prueba.

El propietario conserva esta fuente pública por versión desplegada y durante al menos doce meses después de su cese conforme a RPL1.5. Componentes de terceros mantienen sus propias licencias y condiciones; la elegibilidad comercial de QuestPDF no se certifica para otros usuarios.
