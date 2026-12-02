/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Common;
using OpenSource1.Application.Features.Inventario.Consultas.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Inventario.Consultas;

/// <summary>
/// Validación común de las vistas de inventario (Review Focus 5): los filtros inválidos son 400 con <c>Campo</c>, nunca 500.
/// Página &lt; 1 y tamaño fuera de [1, 200] se normalizan (<see cref="PageRequest.Normalizar"/>); una página enorme no es error:
/// <see cref="PageRequest.Offset"/> se acota a <c>int.MaxValue</c> y la vista responde 200 con una página vacía, como el resto.
/// </summary>
internal static class InventarioConsultasValidacion
{
    public static List<Error> Validar(
        DateOnly? desde, DateOnly? hasta, int? tipoMovimiento, int? tipoOrigen)
    {
        var errores = new List<Error>();
        if (desde is { } d && hasta is { } h && d > h)
        {
            errores.Add(new Error("inventario.rango_fechas_invalido", "La fecha 'desde' no puede ser posterior a 'hasta'.", "Desde"));
        }

        if (tipoMovimiento is { } tm && !Definido<TipoMovimientoInventario>(tm))
        {
            errores.Add(new Error(
                "inventario.tipo_movimiento_invalido",
                $"El tipo de movimiento {tm} no es válido (1 Compra, 2 Venta, 3 Ajuste positivo, 4 Ajuste negativo, 5 Transferencia).",
                "TipoMovimiento"));
        }

        if (tipoOrigen is { } to && !Definido<TipoOrigenMovimiento>(to))
        {
            errores.Add(new Error(
                "inventario.tipo_origen_invalido",
                $"El tipo de origen {to} no es válido (1 Diario, 2 Factura de venta, 3 Ajuste de costo, 4 Costo de inventario, 5 Cobro, 99 Migración).",
                "TipoOrigen"));
        }

        return errores;
    }

    /// <summary>Los enums del libro son <c>smallint</c>: un valor fuera de <c>short</c> nunca está definido.</summary>
    private static bool Definido<TEnum>(int valor)
        where TEnum : struct, Enum =>
        valor is >= short.MinValue and <= short.MaxValue && Enum.IsDefined(typeof(TEnum), (short)valor);
}

public sealed class ListMovimientosProductoVistaQueryHandler(IInventarioConsultasReadRepository repository)
    : IRequestHandler<ListMovimientosProductoVistaQuery, Result<PagedResult<MovimientoProductoVistaResponse>>>
{
    public async Task<Result<PagedResult<MovimientoProductoVistaResponse>>> Handle(
        ListMovimientosProductoVistaQuery request, CancellationToken cancellationToken)
    {
        var c = request.Criterios;
        var errores = InventarioConsultasValidacion.Validar(c.Desde, c.Hasta, c.TipoMovimiento, c.TipoOrigen);
        if (errores.Count > 0)
        {
            return Result<PagedResult<MovimientoProductoVistaResponse>>.Fallo([.. errores]);
        }

        return Result<PagedResult<MovimientoProductoVistaResponse>>.Exito(
            await repository.ListMovimientosProductoAsync(c, request.Paginacion, cancellationToken));
    }
}

public sealed class ListMovimientosValorVistaQueryHandler(IInventarioConsultasReadRepository repository)
    : IRequestHandler<ListMovimientosValorVistaQuery, Result<PagedResult<MovimientoValorVistaResponse>>>
{
    public async Task<Result<PagedResult<MovimientoValorVistaResponse>>> Handle(
        ListMovimientosValorVistaQuery request, CancellationToken cancellationToken)
    {
        var c = request.Criterios;
        var errores = InventarioConsultasValidacion.Validar(c.Desde, c.Hasta, c.TipoMovimiento, c.TipoOrigen);
        if (errores.Count > 0)
        {
            return Result<PagedResult<MovimientoValorVistaResponse>>.Fallo([.. errores]);
        }

        return Result<PagedResult<MovimientoValorVistaResponse>>.Exito(
            await repository.ListMovimientosValorAsync(c, request.Paginacion, cancellationToken));
    }
}

public sealed class ListExistenciasVistaQueryHandler(IInventarioConsultasReadRepository repository)
    : IRequestHandler<ListExistenciasVistaQuery, Result<ExistenciasVistaResponse>>
{
    public async Task<Result<ExistenciasVistaResponse>> Handle(ListExistenciasVistaQuery request, CancellationToken cancellationToken)
    {
        // Fecha de corte por defecto: hoy (mismo criterio de "hoy" que el resto de handlers).
        var criterios = request.Criterios with { Fecha = request.Criterios.Fecha ?? DateOnly.FromDateTime(DateTime.UtcNow) };
        return Result<ExistenciasVistaResponse>.Exito(
            await repository.ListExistenciasAsync(criterios, request.Paginacion, cancellationToken));
    }
}
