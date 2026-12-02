/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;
using OpenSource1.Application.Features.Busqueda.Dtos;

namespace OpenSource1.Blazor.Services;

public sealed class BusquedaApiClient(HttpClient httpClient, ILogger<BusquedaApiClient> logger) : IBusquedaApiClient
{
    public Task<ConsultaResultado<BusquedaGlobalResponse>> BuscarAsync(string q, int limite = 5, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(q);
        var url = $"api/busqueda?q={Uri.EscapeDataString(q.Trim())}&limite={limite.ToString(CultureInfo.InvariantCulture)}";
        return ConsultasApi.GetAsync<BusquedaGlobalResponse>(
            httpClient, url, "los resultados de la búsqueda", "No tiene permisos para buscar registros.", logger,
            cancellationToken: cancellationToken);
    }
}
