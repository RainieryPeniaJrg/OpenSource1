/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.MovimientosCliente;

/// <summary>
/// Filtros de <c>GET api/clientes/{id}/movimientos</c>: rango de <c>FechaRegistro</c> (ambos extremos incluidos),
/// <see cref="SoloAbiertos"/> (<c>true</c> = restante ≠ 0, <c>false</c> = restante = 0, <c>null</c> = todos) y, desde la Task 7.3,
/// <see cref="TipoDocumento"/> (valor de <c>TipoDocumentoCliente</c> como entero; uno no definido → 400) y
/// <see cref="FechaCorte"/>: con ella el restante (y por tanto la marca de abierto y el filtro de abiertos) se calcula A ESA
/// FECHA con la misma regla que el estado de cuenta, y los movimientos registrados después no se devuelven. Sin ella, el
/// restante es el actual (contrato de la Fase 6).
/// </summary>
public sealed record MovimientoClienteSearchCriteria(
    Guid SocioNegocioId,
    DateOnly? Desde = null,
    DateOnly? Hasta = null,
    bool? SoloAbiertos = null,
    int? TipoDocumento = null,
    DateOnly? FechaCorte = null);
