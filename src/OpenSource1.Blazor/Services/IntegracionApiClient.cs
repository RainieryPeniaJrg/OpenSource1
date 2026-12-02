/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using OpenSource1.Application.Integration.Queries;
namespace OpenSource1.Blazor.Services;

public sealed class IntegracionApiClient(HttpClient client)
{
    public async Task<(IntegracionPagina? Data, string? Error)> ConsultarAsync(IntegracionFiltro filter)
    {
        var query = $"page={filter.Page}&pageSize={filter.PageSize}";
        if (filter.EventId is {} id) query += $"&eventId={id}";
        if (filter.VentaId is {} sale) query += $"&ventaId={sale}";
        if (!string.IsNullOrEmpty(filter.Estado)) query += "&estado=" + Uri.EscapeDataString(filter.Estado);
        try
        {
            using var response = await client.GetAsync("api/integracion/eventos?"+query);
            if (response.IsSuccessStatusCode) return (await response.Content.ReadFromJsonAsync<IntegracionPagina>(), null);
            return (null, response.StatusCode == HttpStatusCode.Forbidden
                ? "No tiene permiso para consultar la mensajería." : "No se pudo consultar la mensajería. Revise los filtros o reintente.");
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException)
        { return (null, "La API no está disponible. Los datos guardados no se han eliminado."); }
    }
    public async Task<(bool Success, string? Error)> ReintentarAsync(Guid id)
    {
        try
        {
            using var response = await client.PostAsJsonAsync($"api/integracion/eventos/{id}/reintentar", new { confirmar = true });
            return response.IsSuccessStatusCode ? (true, null) :
                (false, response.StatusCode == HttpStatusCode.Conflict ? "El evento se está procesando. Reintente más tarde." : "No se pudo solicitar el reintento. Verifique sus permisos y el evento.");
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException)
        { return (false, "La API no está disponible. No se confirmó el reintento."); }
    }
}
