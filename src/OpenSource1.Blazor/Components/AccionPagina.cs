/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;

namespace OpenSource1.Blazor.Components;

/// <summary>
/// Acción de <see cref="PageToolbar"/> o de <see cref="TarjetaAcciones"/> (Fix-Features B1). <c>UrlConId</c> recibe el id
/// seleccionado (null sin selección). <c>Permiso</c> es una política (ApplicationPolicies.*): sin permiso la acción no se
/// muestra. <c>RequiereSeleccion</c>: sin selección se muestra deshabilitada con <see cref="PageToolbar.SinSeleccion"/>.
/// <c>LlevaRetorno</c> (Puerta C): la acción abre un alta con Cancelar; si la barra o la tarjeta reciben <c>RetornoUrl</c>, el
/// enlace lo lleva como <c>returnUrl</c> para volver a la página de origen.
/// </summary>
public sealed record AccionPagina(
    string Etiqueta, string Icono, Func<string?, string> UrlConId, string? Permiso = null, bool RequiereSeleccion = false,
    bool LlevaRetorno = false)
{
    /// <summary>Enlace de la acción para <paramref name="id"/>; con <c>LlevaRetorno</c> y <paramref name="retornoUrl"/>, añade returnUrl.</summary>
    public string Href(string? id, string? retornoUrl) =>
        LlevaRetorno && !string.IsNullOrWhiteSpace(retornoUrl) ? RetornoLocal.ConRetorno(UrlConId(id), retornoUrl) : UrlConId(id);
}

public sealed record Miga(string Texto, string? Href = null);

/// <summary>Evaluación de una política suelta; para filtrar listas de acciones usa <see cref="PermisosPagina.FiltrarAsync"/>.</summary>
public static class AccionesPermitidas
{
    public static async Task<bool> PuedeAsync(IAuthorizationService autorizacion, ClaimsPrincipal usuario, string? permiso) =>
        permiso is null || (await autorizacion.AuthorizeAsync(usuario, permiso)).Succeeded;
}
