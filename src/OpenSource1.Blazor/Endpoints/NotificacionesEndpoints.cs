/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.WebUtilities;
using OpenSource1.Application.Security;
using OpenSource1.Blazor.Services;

namespace OpenSource1.Blazor.Endpoints;

public static class NotificacionesEndpoints
{
    public static IEndpointRouteBuilder MapNotificaciones(this IEndpointRouteBuilder endpoints)
    {
        const string roles=ApplicationRoles.Administrator+","+ApplicationRoles.Supervisor;
        endpoints.MapGet("/notificaciones/resumen",async (HttpContext http,NotificacionesApiClient api,CancellationToken ct)=>
        {
            http.Response.Headers.CacheControl="no-store";
            var result=await api.ResumenAsync(ct);
            return result.Data is {} summary && result.Status==200
                ? Results.Json(new {noLeidas=summary.NoLeidas})
                : Results.Json(new {status=result.Status,code=result.Code},statusCode:result.Status);
        }).RequireAuthorization(p=>p.RequireAuthenticatedUser().RequireRole(roles.Split(',')));
        endpoints.MapPost("/notificaciones/{eventId}/leida",(string eventId,HttpContext http,IAntiforgery csrf,NotificacionesApiClient api,CancellationToken ct)=>
            Mark(http,csrf,api,eventId,ct)).RequireAuthorization(p=>p.RequireAuthenticatedUser().RequireRole(roles.Split(',')));
        endpoints.MapPost("/notificaciones/leidas",(HttpContext http,IAntiforgery csrf,NotificacionesApiClient api,CancellationToken ct)=>
            Mark(http,csrf,api,null,ct)).RequireAuthorization(p=>p.RequireAuthenticatedUser().RequireRole(roles.Split(',')));
        return endpoints;
    }
    private static async Task<IResult> Mark(HttpContext http,IAntiforgery csrf,NotificacionesApiClient api,string? eventId,CancellationToken ct)
    {
        http.Response.Headers.CacheControl="no-store";
        try { await csrf.ValidateRequestAsync(http); }
        catch(AntiforgeryValidationException) { return Results.BadRequest(new { status=400,code="solicitud_no_valida" }); }
        Guid id=default;
        if(eventId is not null && (!Guid.TryParse(eventId,out id)||id==Guid.Empty)) return Results.BadRequest(new { status=400,code="solicitud_no_valida" });
        if(!http.Request.HasFormContentType) return Results.BadRequest(new { status=400,code="solicitud_no_valida" });
        IFormCollection form;
        try { form=await http.Request.ReadFormAsync(ct); }
        catch(Exception error) when (!ct.IsCancellationRequested && (error is InvalidDataException or IOException))
        {
            // Malformed client forms stay local; never expose parser diagnostics or swallow cancellation.
            return Results.BadRequest(new { status=400,code="solicitud_no_valida" });
        }
        // A fixed local destination, never a posted return URL; preserve only the documented filter/page.
        var page=int.TryParse(form["pagina"],out var p)&&p>0?p:1;
        var unread=bool.TryParse(form["soloNoLeidas"],out var u)&&u;
        var result=eventId is null ? await api.MarcarTodasAsync(ct) : await api.MarcarAsync(id,ct);
        var target=QueryHelpers.AddQueryString("/notificaciones",new Dictionary<string,string?> {
            ["pagina"]=page.ToString(System.Globalization.CultureInfo.InvariantCulture),["soloNoLeidas"]=unread?"true":"false",
            ["estado"]=result.Status is >=200 and <300 ? "leida" : result.Code });
        http.Response.Headers.Location=target;
        return Results.StatusCode(StatusCodes.Status303SeeOther);
    }
}
