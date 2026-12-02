/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Http;

namespace OpenSource1.Blazor.Services;

public interface IFileStorageService
{
    /// <summary>
    /// Guarda la imagen subida (si la hay) y devuelve su ruta. NO borra la imagen anterior: quien llama la
    /// borra con <see cref="DeleteIfExistsAsync"/> solo cuando la API confirmó el cambio (y borra la nueva si la API lo rechazó),
    /// para no dejar el registro apuntando a un fichero ya borrado. Sin fichero subido devuelve la ruta vigente si es válida
    /// (una ruta vigente que no cumple la regla se descarta: devuelve <c>null</c>).
    /// </summary>
    Task<string?> SaveClientImageAsync(HttpContext httpContext, string fieldName, string? currentRelativePath, CancellationToken cancellationToken = default);
    Task<string?> SaveProductImageAsync(HttpContext httpContext, string fieldName, string? currentRelativePath, CancellationToken cancellationToken = default);
    Task<string?> SaveProfileImageAsync(HttpContext httpContext, string fieldName, string? currentRelativePath, CancellationToken cancellationToken = default);

    /// <summary>
    /// Borra la imagen <paramref name="relativePath"/> SOLO si es <c>/uploads/&lt;carpeta&gt;/&lt;fichero&gt;</c> de la
    /// <paramref name="carpeta"/> de la entidad (<c>RutaImagen.Carpeta*</c>) y el fichero resuelto es hijo directo de esa
    /// carpeta y no es un enlace simbólico. Cualquier otra ruta se ignora (aviso en el log, sin excepción).
    /// </summary>
    Task DeleteIfExistsAsync(string? relativePath, string carpeta, CancellationToken cancellationToken = default);
}
