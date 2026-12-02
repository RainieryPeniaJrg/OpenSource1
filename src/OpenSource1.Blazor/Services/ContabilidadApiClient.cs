/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using OpenSource1.Application.Services.Contabilidad;

namespace OpenSource1.Blazor.Services;

public sealed class ContabilidadApiClient(HttpClient httpClient, ILogger<ContabilidadApiClient> logger) : IContabilidadApiClient
{
    private const string BaseRoute = "api/contabilidad";

    public async Task<PosteoCostoOperationResult> PostearCostoInventarioAsync(CancellationToken cancellationToken = default)
    {
        using var response = await httpClient.PostAsync($"{BaseRoute}/postear-costo-inventario", content: null, cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var payload = await response.Content.ReadFromJsonAsync<ResultadoPosteoCostoInventario>(cancellationToken);
            if (payload is null)
            {
                // Un 200 sin resumen no se da por éxito: la página mostraría "contabilizado" sin saber qué quedó pendiente.
                logger.LogWarning("Postear costo de inventario returned {StatusCode} with a null body.", response.StatusCode);
                return new PosteoCostoOperationResult(false, "La API no devolvió el resumen del batch de costo de inventario.");
            }

            return new PosteoCostoOperationResult(true, "Costo de inventario contabilizado.", payload);
        }

        var body = await response.Content.ReadAsStringAsync(cancellationToken);
        logger.LogWarning("Postear costo de inventario returned {StatusCode}. Body: {Body}", response.StatusCode, body);

        // Mensajes reales de la API en 400/409 (mismo criterio que el resto de clientes); genérico por estado en lo demás.
        var mensajes = response.StatusCode is HttpStatusCode.BadRequest or HttpStatusCode.Conflict ? ApiRespuestas.ExtraerMensajes(body) : [];
        var safe = response.StatusCode switch
        {
            HttpStatusCode.Unauthorized => "Debe iniciar sesión nuevamente.",
            HttpStatusCode.Forbidden => "No tiene permisos para contabilizar el costo de inventario.",
            _ when mensajes.Count > 0 => string.Join(" ", mensajes),
            _ => "No fue posible contabilizar el costo de inventario."
        };
        return new PosteoCostoOperationResult(false, safe, Errors: mensajes);
    }
}
