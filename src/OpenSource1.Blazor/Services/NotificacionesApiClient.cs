/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.WebUtilities;
using OpenSource1.Application.Features.Notificaciones;
using OpenSource1.Blazor.Security;

namespace OpenSource1.Blazor.Services;

public sealed record NotificacionesHttp<T>(int Status, T? Data, string? Code);

/// <summary>No cache: each call crosses the API's current-identity gate with the ERP session bearer.</summary>
public sealed class NotificacionesApiClient(HttpClient client, IHttpContextAccessor accessor)
{
    public Task<NotificacionesHttp<NotificacionesPagina>> ConsultarAsync(NotificacionesFiltro filtro, CancellationToken ct) =>
        Send<NotificacionesPagina>(HttpMethod.Get,QueryHelpers.AddQueryString("api/notificaciones", new Dictionary<string,string?> {
            ["pagina"]=filtro.Pagina.ToString(System.Globalization.CultureInfo.InvariantCulture),
            ["tamanoPagina"]=filtro.TamanoPagina.ToString(System.Globalization.CultureInfo.InvariantCulture),
            ["soloNoLeidas"]=filtro.SoloNoLeidas ? "true" : "false" }),ct);
    public async Task<NotificacionesHttp<NotificacionesResumen>> ResumenAsync(CancellationToken ct)
    {
        var result=await Send<NotificacionesResumen>(HttpMethod.Get,"api/notificaciones/resumen",ct);
        return result.Data is { NoLeidas: < 0 } ? new(502,null,"respuesta_no_valida") : result;
    }
    public Task<NotificacionesHttp<object>> MarcarAsync(Guid eventId,CancellationToken ct) => Send<object>(HttpMethod.Post,$"api/notificaciones/{eventId}/leida",ct);
    public Task<NotificacionesHttp<object>> MarcarTodasAsync(CancellationToken ct) => Send<object>(HttpMethod.Post,"api/notificaciones/leidas",ct);

    private async Task<NotificacionesHttp<T>> Send<T>(HttpMethod method,string path,CancellationToken ct)
    {
        try
        {
            using var request=new HttpRequestMessage(method,path);
            using var response=await client.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,ct);
            var status=(int)response.StatusCode;
            if(status==401 && accessor.HttpContext is {} http)
            {
                http.Session.Remove(AuthSessionKeys.AccessToken);
                http.Session.Remove(AuthSessionKeys.ExpiresAtUtc);
                await http.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
                http.User=new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity());
            }
            if(!response.IsSuccessStatusCode) return new(status,default,Code(status));
            if(method==HttpMethod.Post) return new(status,default,null);
            var data=await response.Content.ReadFromJsonAsync<T>(cancellationToken:ct);
            return data is null ? new(502,default,"respuesta_no_valida") : new(status,data,null);
        }
        catch(OperationCanceledException) when(ct.IsCancellationRequested) { throw; }
        catch(Exception ex) when(ex is HttpRequestException or OperationCanceledException) { return new(503,default,"servicio_no_disponible"); }
        catch(JsonException) { return new(502,default,"respuesta_no_valida"); }
    }
    public static string Code(int status) => status switch {
        401=>"sesion_no_valida",403=>"acceso_denegado",503=>"servicio_no_disponible",
        400=>"datos_no_validos",404=>"no_existe",_=>"error_servicio" };
}
