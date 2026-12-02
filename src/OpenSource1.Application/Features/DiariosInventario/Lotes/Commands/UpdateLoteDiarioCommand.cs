/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.DiariosInventario.Lotes.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.DiariosInventario.Lotes.Commands;

/// <summary>
/// Modificación de un lote de diario. <c>Codigo</c> y <c>Nombre</c> son de reemplazo completo (mismo
/// patrón que Almacen). <c>SerieId</c> tiene semántica de MODIFICACIÓN PARCIAL: <see langword="null"/>
/// (ausente) = conservar la serie actual; <see cref="Guid.Empty"/> = limpiarla (usar la de la plantilla);
/// un id concreto = usar esa serie. <c>Bloqueado</c> es <see langword="null"/> = conservar.
/// <c>Xmin</c> es obligatorio: es el valor visto por el cliente al leer el lote (concurrencia optimista
/// vía <c>xmin</c> de Postgres); si no coincide con el vigente, la modificación falla con 409
/// <c>entidad.modificada_por_otro</c>.
/// </summary>
public sealed record UpdateLoteDiarioCommand(
    Guid Id,
    string Codigo,
    string Nombre,
    Guid? SerieId,
    bool? Bloqueado,
    long Xmin) : IRequest<Result<LoteDiarioResponse>>;
