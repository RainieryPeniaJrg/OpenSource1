/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;
using OpenSource1.Application.Services.Inventario;

namespace OpenSource1.Api.Infrastructure;

/// <summary>
/// <see cref="IUsuarioActual"/> a partir de los claims del JWT de la petición (<c>ClaimTypes.Name</c> y
/// <c>ClaimTypes.NameIdentifier</c>, los que emite <c>AuthService</c>). Sin petición o sin usuario autenticado vale
/// <c>"system"</c> sin id, igual que <c>UsuarioActualSistema</c> y la auditoría de <c>UnitOfWork</c>.
/// </summary>
public sealed class UsuarioActualHttp(IHttpContextAccessor httpContextAccessor) : IUsuarioActual
{
    private ClaimsPrincipal? Usuario => httpContextAccessor.HttpContext?.User;

    public string Nombre
    {
        get
        {
            var nombre = Usuario?.Identity?.Name;
            return string.IsNullOrWhiteSpace(nombre) ? "system" : nombre;
        }
    }

    public Guid? Id =>
        Guid.TryParse(Usuario?.FindFirstValue(ClaimTypes.NameIdentifier), out var id) ? id : null;
}
