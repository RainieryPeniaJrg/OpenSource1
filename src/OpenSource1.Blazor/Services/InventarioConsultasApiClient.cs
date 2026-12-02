/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;
using OpenSource1.Application.Features.Inventario.Consultas;
using OpenSource1.Application.Features.Inventario.Consultas.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Blazor.Services;

public sealed class InventarioConsultasApiClient(HttpClient httpClient, ILogger<InventarioConsultasApiClient> logger)
    : IInventarioConsultasApiClient
{
    private const string BaseRoute = "api/inventario";

    public Task<ConsultaResultado<PagedResult<MovimientoProductoVistaResponse>>> ListMovimientosProductoAsync(
        MovimientoProductoVistaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(criterios);
        var parameters = FiltrosMovimientos(
            criterios.ProductoId, criterios.AlmacenId, criterios.Desde, criterios.Hasta, criterios.TipoMovimiento,
            criterios.TipoOrigen, criterios.NumeroDocumento);
        return GetAsync<PagedResult<MovimientoProductoVistaResponse>>(
            ApiRespuestas.ConPaginacion($"{BaseRoute}/movimientos-producto", parameters, paginacion), "los movimientos de producto",
            cancellationToken);
    }

    public Task<ConsultaResultado<PagedResult<MovimientoValorVistaResponse>>> ListMovimientosValorAsync(
        MovimientoValorVistaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(criterios);
        var parameters = FiltrosMovimientos(
            criterios.ProductoId, criterios.AlmacenId, criterios.Desde, criterios.Hasta, criterios.TipoMovimiento,
            criterios.TipoOrigen, criterios.NumeroDocumento);
        if (criterios.SoloAjustes)
        {
            parameters.Add("soloAjustes=true");
        }

        return GetAsync<PagedResult<MovimientoValorVistaResponse>>(
            ApiRespuestas.ConPaginacion($"{BaseRoute}/movimientos-valor", parameters, paginacion), "los movimientos de valor",
            cancellationToken);
    }

    public Task<ConsultaResultado<ExistenciasVistaResponse>> ListExistenciasAsync(
        ExistenciaVistaCriterios criterios, PageRequest paginacion, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(criterios);
        var parameters = new List<string>();
        if (criterios.AlmacenId is { } almacenId) parameters.Add($"almacenId={almacenId}");
        if (criterios.ProductoId is { } productoId) parameters.Add($"productoId={productoId}");
        if (!string.IsNullOrWhiteSpace(criterios.Texto)) parameters.Add($"texto={Uri.EscapeDataString(criterios.Texto.Trim())}");
        if (criterios.Fecha is { } fecha) parameters.Add($"fecha={Fecha(fecha)}");
        if (criterios.SoloConExistencia) parameters.Add("soloConExistencia=true");

        return GetAsync<ExistenciasVistaResponse>(
            ApiRespuestas.ConPaginacion($"{BaseRoute}/existencias", parameters, paginacion), "las existencias", cancellationToken);
    }

    private static List<string> FiltrosMovimientos(
        Guid? productoId, Guid? almacenId, DateOnly? desde, DateOnly? hasta, int? tipoMovimiento, int? tipoOrigen,
        string? numeroDocumento)
    {
        var parameters = new List<string>();
        if (productoId is { } p) parameters.Add($"productoId={p}");
        if (almacenId is { } a) parameters.Add($"almacenId={a}");
        if (desde is { } d) parameters.Add($"desde={Fecha(d)}");
        if (hasta is { } h) parameters.Add($"hasta={Fecha(h)}");
        if (tipoMovimiento is { } tm) parameters.Add($"tipoMovimiento={tm.ToString(CultureInfo.InvariantCulture)}");
        if (tipoOrigen is { } to) parameters.Add($"tipoOrigen={to.ToString(CultureInfo.InvariantCulture)}");
        if (!string.IsNullOrWhiteSpace(numeroDocumento)) parameters.Add($"numeroDocumento={Uri.EscapeDataString(numeroDocumento.Trim())}");
        return parameters;
    }

    private static string Fecha(DateOnly fecha) => fecha.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);

    private Task<ConsultaResultado<T>> GetAsync<T>(string url, string entidad, CancellationToken cancellationToken) =>
        ConsultasApi.GetAsync<T>(
            httpClient, url, entidad, "No tiene permisos para consultar el inventario.", logger, cancellationToken: cancellationToken);
}
