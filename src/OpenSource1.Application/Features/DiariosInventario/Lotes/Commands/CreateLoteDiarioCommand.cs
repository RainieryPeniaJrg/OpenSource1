/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.DiariosInventario.Lotes.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.DiariosInventario.Lotes.Commands;

/// <summary>
/// Alta de un lote de diario. <c>PlantillaDiarioId</c> es inmutable tras el alta (no forma parte de
/// <see cref="UpdateLoteDiarioCommand"/>): cambiarla movería el lote a otra familia de tipos de
/// movimiento permitidos, invalidando en silencio las líneas ya capturadas.
/// </summary>
public sealed record CreateLoteDiarioCommand(
    Guid PlantillaDiarioId,
    string Codigo,
    string Nombre,
    Guid? SerieId,
    bool Bloqueado) : IRequest<Result<LoteDiarioResponse>>;
