/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.DiariosInventario.Lineas;

/// <summary>
/// Datos de una línea a validar/calcular, comunes a Create y Update (el PUT es de reemplazo completo:
/// no hay semántica "null = conservar" aquí, a diferencia de otros maestros — una línea de diario es
/// un borrador de un solo paso, no un registro con campos opcionales de larga vida).
/// </summary>
public sealed record LineaDiarioDatos(
    Guid LoteDiarioId,
    DateOnly FechaRegistro,
    DateOnly FechaDocumento,
    string? NumeroDocumento,
    TipoMovimientoInventario TipoMovimiento,
    Guid ProductoId,
    Guid AlmacenId,
    Guid? AlmacenDestinoId,
    Guid UnidadMedidaId,
    decimal Cantidad,
    decimal? CostoUnitario,
    string? Descripcion);

/// <summary>
/// Resultado de validar y calcular una línea: el factor congelado, el importe de costo, y los
/// códigos/nombres resueltos durante la validación (para construir la respuesta sin una segunda
/// consulta, mismo patrón que <c>ProductoReglas.ResolverReferenciasAsync</c>).
/// </summary>
public sealed record LineaDiarioCalculo(
    decimal CantidadPorUnidadMedida,
    decimal ImporteCosto,
    string ProductoCodigo,
    string ProductoNombre,
    string AlmacenCodigo,
    string? AlmacenDestinoCodigo,
    string UnidadMedidaCodigo);
